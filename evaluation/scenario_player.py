# Starts CrowdNav with a scenario, inside the crowdnav container.
# CrowdNav has no scenario player, so this file adds one without changing CrowdNav's own files.
# It reads /run/scenario.json and writes /run/trips.csv and /run/route_requests.csv.
import json
import os
import random
import sys

scenario = json.load(open("/run/scenario.json"))
seed = scenario["seed"]

# Python's hash seed has to be set before Python starts, so start once more with it
if os.environ.get("PYTHONHASHSEED") != str(seed):
    os.environ["PYTHONHASHSEED"] = str(seed)
    os.execv(sys.executable, [sys.executable, __file__])

os.chdir("/app")
sys.path.insert(0, "/app")

import traci
from app import Boot, Config
from app.entity import Car as car_module
from app.entity.CarRegistry import CarRegistry
from app.routing import CustomRouter as router_module
from app.routing.RoutingEdge import RoutingEdge
from app.simulation.Simulation import Simulation
from app.streaming import RTXConnector, RTXForward

Car = car_module.Car
Router = router_module.CustomRouter


# ---------- Random seed ----------
# CrowdNav gets its own generator, because the Kafka client also uses the global one
generator = random.Random(seed)
random.seed(seed)
car_module.random = generator
router_module.random = generator.random
router_module.gauss = generator.gauss
Car.generate_complaint = lambda car, overhead: int(overhead > 2.5 and generator.random() > 0.5)

start_sumo = traci.start
traci.start = lambda command: start_sumo(command + ["--seed", str(seed)])


# ---------- Start configuration ----------
def apply_start_configuration():
    start = scenario["start"]
    Router.explorationPercentage = start["exploration_percentage"]
    Router.reRouteEveryTicks = start["re_route_every_ticks"]
    Router.routeRandomSigma = start["route_random_sigma"]
    Router.averageEdgeDurationFactor = start["average_edge_duration_factor"]
    Router.maxSpeedAndLengthFactor = start["max_speed_and_length_factor"]
    Router.freshnessCutOffValue = start["freshness_cut_off_value"]
    Router.freshnessUpdateFactor = start["freshness_update_factor"]
    RoutingEdge.edgeAverageInfluence = start["edge_average_influence"]


Simulation.applyFileConfig = apply_start_configuration


# ---------- Events ----------
simulation_step = traci.simulationStep


# Applies the events of this tick, then lets SUMO do the step
def step_with_events():
    for event in scenario["events"]:
        if event["tick"] == Simulation.tick:
            print("scenario:", event["what"], "at tick", Simulation.tick, flush=True)
            if "cars" in event:
                CarRegistry.totalCarCounter = event["cars"]
                CarRegistry.applyCarCounter()
            for road, speed in event.get("speeds", {}).items():
                traci.edge.setMaxSpeed(road, speed)
    simulation_step()


traci.simulationStep = step_with_events

check_for_command = RTXConnector.checkForNewConfiguration


# The number of cars belongs to the scenario, a late command must not set it back
def command_without_cars():
    command = check_for_command()
    if command is not None:
        command.pop("total_car_counter", None)
    return command


RTXConnector.checkForNewConfiguration = command_without_cars


# ---------- Logs ----------
trips_file = open("/run/trips.csv", "w", buffering=1)
trips_file.write("tick,overhead\n")
requests_file = open("/run/route_requests.csv", "w", buffering=1)
requests_file.write("tick,route_requests\n")
route_requests = 0

publish = RTXForward.publish


# Every finished trip goes to Kafka as before and also into our file
def publish_and_log(message, topic):
    if topic == Config.kafkaTopicTrips:
        trips_file.write(f"{message['tick']},{message['overhead']:.6f}\n")
    publish(message, topic)


RTXForward.publish = publish_and_log

new_route = Car._Car__createNewRoute
process_tick = Car.processTick


# A request at the start of every trip
def new_route_counted(car, tick):
    global route_requests
    route_requests += 1
    return new_route(car, tick)


# and one at every re-route of a smart car
def process_tick_counted(car, tick):
    global route_requests
    if car.smartCar and 0 < Router.reRouteEveryTicks <= car.lastRerouteCounter + 1:
        route_requests += 1
    process_tick(car, tick)


Car._Car__createNewRoute = new_route_counted
Car.processTick = process_tick_counted

process_all_cars = CarRegistry.processTick


# The total so far, every 100 ticks
def process_all_and_log(tick):
    process_all_cars(tick)
    if tick % 100 == 0:
        requests_file.write(f"{tick},{route_requests}\n")


CarRegistry.processTick = process_all_and_log


Boot.start(0, False, False)
