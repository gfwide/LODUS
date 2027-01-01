import argparse
import json
import sys
from pathlib import Path

import environment
import population
from random_inst import FixedRandom
from simulation_logger import LoggerDefaultRecordKey, SimulationLogger

sys.path.insert(0, str(Path(__file__).resolve().parent / "Plugins"))
from BusTimeSteps import BusTimeSteps


BUS_ROUTE = ("Humaitá", "Navegantes", "São Geraldo")
TEST_PASSENGERS = 100
OUTPUT_NAME = "94Regions_Levy-bus-test"


def load_bus_test_graph(json_path: Path, route: tuple[str, ...]):
    with json_path.open(encoding="utf-8") as input_file:
        description = json.load(input_file)

    regions_by_name = {
        region["name"]: region
        for region in description["regions"]
    }
    missing_regions = [name for name in route if name not in regions_by_name]
    if missing_regions:
        raise ValueError(f"Neighborhoods not found in {json_path}: {missing_regions}")

    block_template = population.BlockTemplate()
    for property_name, values in description["population_template"].items():
        block_template.add_bucket(property_name, tuple(values))

    graph = environment.EnvironmentGraph()
    graph.original_block_template = block_template

    for neighborhood in route:
        region_description = regions_by_name[neighborhood]
        nodes_description = region_description["nodes"]
        if "bus_stop" not in nodes_description:
            raise ValueError(f"{neighborhood} has no bus_stop node in {json_path}")

        region_template = environment.EnvRegionTemplate()
        for node_name, node_description in nodes_description.items():
            node_template = environment.EnvNodeTemplate()
            for key, value in node_description.get("characteristics", {}).items():
                node_template.add_characteristic(key, value)
            region_template.add_template_node(node_name, node_template)

        graph.add_region(
            region_description["image_position"],
            region_template,
            neighborhood,
        )

        total_population = sum(region_description["population"])
        if total_population > 0:
            home = graph.get_node_by_name(neighborhood, "home")
            home.add_blob(
                population.BlobFactory(block_template).Generate(
                    graph.get_region_by_name(neighborhood).id,
                    home.id,
                    total_population,
                )
            )
            graph.get_region_by_name(neighborhood).population = total_population


    return graph


def run_bus_test(json_path: Path, seed: int | None) -> None:
    FixedRandom(seed)

    # Data Loading
    print(f"Carregando ambiente: {json_path}")
    env_graph = load_bus_test_graph(json_path, BUS_ROUTE)

    # Parameters
    day_duration = 96
    simulation_steps = len(BUS_ROUTE)
    env_graph.routine_day_length = day_duration

    # Load Plugins
    bus_plugin = BusTimeSteps(env_graph)
    env_graph.LoadPlugin(bus_plugin)

    # Logging
    logger = SimulationLogger(OUTPUT_NAME, env_graph, simulation_steps)
    for record_type in (
        LoggerDefaultRecordKey.BLOB_COUNT_GLOBAL,
        LoggerDefaultRecordKey.BLOB_COUNT_REGION,
        LoggerDefaultRecordKey.BLOB_COUNT_NODE,
        LoggerDefaultRecordKey.ENV_GLOBAL_POPULATION,
        LoggerDefaultRecordKey.ENV_REGION_POPULATION,
        LoggerDefaultRecordKey.ENV_NODE_POPULATION,
    ):
        logger.set_default_data_to_record(record_type)
    logger.set_default_data_to_record("metrics")
    logger.set_default_data_to_record("positions")
    logger.set_default_data_to_record("neighbourhood_disserta")
    logger.pop_template = population.PopTemplate()
    logger.start_logging()

    first_stop = bus_plugin.bus_stop[0]
    home = env_graph.get_node_by_name(BUS_ROUTE[0], "home")
    passengers_waiting = home.grab_population(TEST_PASSENGERS)
    boarded_at_stop = sum(blob.get_population_size() for blob in passengers_waiting)
    if boarded_at_stop != TEST_PASSENGERS:
        raise ValueError(
            f"{BUS_ROUTE[0]} does not have {TEST_PASSENGERS} people available for the test."
        )
    first_stop.add_blobs(passengers_waiting)

    initial_population = env_graph.get_population_size()

    print(f"Rota do teste: {' -> '.join(BUS_ROUTE)}")
    print(f"Passageiros iniciais na parada de {BUS_ROUTE[0]}: {first_stop.get_population_size()}")

    # Simulation
    for step in range(simulation_steps):
        env_graph.update_time_step(step % day_duration, step)
        transferred = bus_plugin.advance_bus()
        stop = bus_plugin.bus_stop[step]
        activity = "desembarcaram" if step == simulation_steps - 1 else "embarcaram"
        print(
            f"Passo {step + 1} - {BUS_ROUTE[step]}: {transferred} {activity}; "
            f"na parada={stop.get_population_size()}, "
            f"no ônibus={bus_plugin.bus.get_population_size()}"
        )
        logger.record_frame(env_graph, step)

    final_stop = bus_plugin.bus_stop[-1]
    if (
        first_stop.get_population_size() != TEST_PASSENGERS - bus_plugin.BUS_CAPACITY
        or final_stop.get_population_size() != bus_plugin.BUS_CAPACITY
        or bus_plugin.bus.get_population_size() != 0
        or env_graph.get_population_size() + bus_plugin.bus.get_population_size()
        != initial_population
    ):
        raise AssertionError("The one-route bus test did not preserve the expected passenger counts.")

    logger.compute_composite_data(env_graph, simulation_steps)
    logger.stop_logging(show_figures=False)

    print("Teste concluído: a capacidade foi respeitada e os passageiros desembarcaram na última parada.")
    print(f"Arquivos da simulação salvos em: output_logs/{OUTPUT_NAME}")


def main() -> None:
    default_input = Path(__file__).resolve().parent / "DataInput" / "94Regions_Levy.json"
    parser = argparse.ArgumentParser(description="Run one bus route test on three neighborhoods.")
    parser.add_argument("--f", type=Path, default=default_input, help="94Regions_Levy JSON file.")
    parser.add_argument("--s", type=int, default=None, help="Simulation seed.")
    args = parser.parse_args()
    run_bus_test(args.f, args.s)


if __name__ == "__main__":
    main()
