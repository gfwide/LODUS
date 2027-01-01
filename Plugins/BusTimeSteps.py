import environment


class BusTimeSteps(environment.TimeActionPlugin):

    BUS_CAPACITY = 80 # numero de passageiros no onibus

    time_schedule_N = {
        "domingo": 0,
        "segunda": 15,
        "terça": 15,
        "quarta": 15,
        "quinta": 15,
        "sexta": 15,
        "sábado": 23,
    }
    time_schedule_S = {
        "domingo": 0,
        "segunda": 20,
        "terça": 20,
        "quarta": 20,
        "quinta": 20,
        "sexta": 20,
        "sábado": 23,
    }
    WEEKDAY_NAMES = (
        "domingo",
        "segunda",
        "terça",
        "quarta",
        "quinta",
        "sexta",
        "sábado",
    )

    def __init__(self, env_graph: environment.EnvironmentGraph):
        super().__init__()
        self.graph = env_graph
        self.time_schedule_N = dict(type(self).time_schedule_N)
        self.time_schedule_S = dict(type(self).time_schedule_S)
        self.bus_stop = [
            node
            for region in self.graph.region_list
            for node in region.node_list
            if node.name == "bus_stop"
        ]
        self.bus = environment.EnvNode()
        self.bus.name = "bus"
        self.bus.routine = environment.Routine()
        self.current_stop_index = 0
        if self.bus_stop:
            self._place_bus_at_stop(self.bus_stop[0])

    def _place_bus_at_stop(self, bus_stop: environment.EnvNode) -> None:
        destination_region = self.graph.get_region_by_name(bus_stop.containing_region_name)

        if self.bus.containing_region_name is None:
            destination_region.add_node(self.bus)
            self.graph.node_list.append(self.bus)
            self.graph.node_dict["bus"] = self.bus
            self.graph.node_id_dict[self.bus.id] = self.bus
        elif self.bus.containing_region_name != destination_region.name:
            current_region = self.graph.get_region_by_name(self.bus.containing_region_name)
            current_region.node_list.remove(self.bus)
            current_region.node_dict.pop(self.bus.name)
            destination_region.add_node(self.bus)

        self.bus.characteristics["image_position"] = bus_stop.characteristics.get(
            "image_position",
            destination_region.position,
        )

    def advance_bus(self) -> int:
        if len(self.bus_stop) < 2:
            raise ValueError("The bus route needs at least two bus_stop nodes.")

        current_stop = self.bus_stop[self.current_stop_index]
        self._place_bus_at_stop(current_stop)
        is_final_stop = self.current_stop_index == len(self.bus_stop) - 1

        if is_final_stop:
            passengers = self.bus.grab_population(self.bus.get_population_size())
            for passenger_blob in passengers:
                passenger_blob.frame_origin_node = current_stop.id
            current_stop.add_blobs(passengers)
            self.current_stop_index = 0
            return sum(blob.get_population_size() for blob in passengers)

        available_seats = self.BUS_CAPACITY - self.bus.get_population_size()
        if available_seats > 0:
            passengers = current_stop.grab_population(available_seats)
            for passenger_blob in passengers:
                passenger_blob.frame_origin_node = current_stop.id
            self.bus.add_blobs(passengers)
            boarded = sum(blob.get_population_size() for blob in passengers)
        else:
            boarded = 0

        self.current_stop_index += 1
        return boarded

    def time_schedule_logic(self, current_time, route="N") -> bool:
        """Return whether a scheduled bus departure is due.

        `current_time` can be an absolute simulation step or an object exposing
        `hour` and, optionally, `day`/`weekday`.
        """
        schedule = self.time_schedule_N if route.upper() == "N" else self.time_schedule_S
        day = None

        if hasattr(current_time, "hour"):
            hour = int(getattr(current_time, "hour"))
            day = getattr(current_time, "day", getattr(current_time, "weekday", None))
            absolute_time = getattr(current_time, "time", None)
        else:
            absolute_time = int(current_time)
            hour = absolute_time % getattr(self.graph, "routine_day_length", 96)

        if isinstance(day, str) and day in schedule:
            weekday = day
        else:
            if isinstance(day, int):
                weekday = self.WEEKDAY_NAMES[day % 7]
            elif absolute_time is not None:
                day_length = getattr(self.graph, "routine_day_length", 96)
                weekday = self.WEEKDAY_NAMES[(int(absolute_time) // day_length) % 7]
            else:
                weekday = "segunda"

        trips_per_day = schedule[weekday]
        if trips_per_day <= 0:
            return False

        day_length = getattr(self.graph, "routine_day_length", 96)
        slot = hour % day_length
        return (slot * trips_per_day) % day_length == 0

    def on_time_step(self, hour, time) -> None:
        if self.time_schedule_logic(time if time is not None else hour, "N"):
            self.advance_bus()
