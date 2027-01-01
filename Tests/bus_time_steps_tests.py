import unittest

import environment
import population
from Plugins.BusTimeSteps import BusTimeSteps
from random_inst import FixedRandom


class BusTimeStepsTests(unittest.TestCase):

    def setUp(self):
        FixedRandom(0)
        self.graph = environment.EnvironmentGraph()
        self.stops = []
        block_template = population.BlockTemplate()
        block_template.add_bucket("age", ("adult",))
        blob_factory = population.BlobFactory(block_template)

        for index in range(2):
            region = environment.EnvRegion()
            region.name = f"region_{index}"
            stop = environment.EnvNode()
            stop.name = "bus_stop"
            region.add_node(stop)
            self.graph.region_list.append(region)
            self.graph.region_dict[region.name] = region
            self.graph.region_id_dict[region.id] = region
            self.graph.node_list.append(stop)
            self.graph.node_dict[stop.get_unique_name()] = stop
            self.graph.node_id_dict[stop.id] = stop
            self.stops.append(stop)
            stop.add_blob(blob_factory.Generate(index, stop.id, 100))

        self.plugin = BusTimeSteps(self.graph)

    def test_bus_boards_up_to_capacity_and_unloads_at_final_stop(self):
        first_stop, final_stop = self.stops

        self.assertEqual(self.plugin.advance_bus(), 80)
        self.assertEqual(first_stop.get_population_size(), 20)
        self.assertEqual(self.plugin.bus.get_population_size(), 80)
        self.assertEqual(self.graph.get_population_size(), 200)

        self.assertEqual(self.plugin.advance_bus(), 80)
        self.assertEqual(final_stop.get_population_size(), 180)
        self.assertEqual(self.plugin.bus.get_population_size(), 0)
        self.assertEqual(self.graph.get_population_size(), 200)

    def test_time_schedule_is_instance_safe_and_supports_absolute_steps(self):
        self.graph.routine_day_length = 96

        self.assertFalse(self.plugin.time_schedule_logic(0, "N"))
        self.assertTrue(self.plugin.time_schedule_logic(96, "N"))
        self.assertFalse(self.plugin.time_schedule_logic(96 * 7, "N"))



if __name__ == "__main__":
    unittest.main()
