"""Explicit resource registry: neither table nor column names come from SQL text."""
from dataclasses import dataclass, field
from pydantic import BaseModel
from sqlalchemy import Table
import models as m


@dataclass(frozen=True)
class Resource:
    table: Table
    schema: type[BaseModel]
    filter_action: str = 'get_by_element'
    rename: dict[str, str] = field(default_factory=dict)
    link: Table | None = None
    link_fk: str | None = None


RESOURCES = {
    'ore': Resource(m.ore, m.OreSchema, rename={'production_unit_id': 'Production_unit_id'}),
    'production_unit': Resource(m.production_unit, m.ProductionSchema, rename={
        'object_': 'object', 'absortion_tower_id': 'absortion tower_id',
        'ciclon_id': 'Ciclon_id', 'furn_id': 'Furn_id', 'sensor_id': 'sensor_type_id'}),
    'furn': Resource(m.furn, m.FurnSchema),
    'ciclon': Resource(m.ciclon, m.CiclonSchema, 'get_data_by_element',
                       {'pressure': 'Pressure', 'concentration': 'Concentration'}),
    'absort_tower': Resource(m.absortion_tower, m.AbsortionSchema, 'get_data_by_element'),
    'sensors': Resource(m.sensor, m.SensorSchema, 'get_data_by_element'),
    'user_dev': Resource(m.user_dev, m.UserDevSchema, 'get_data_by_element', {
        'warning_relay_id': 'Warning Relay_id', 'warning_valve_id': 'Warning valve_id'}),
    'relay': Resource(m.warning_relay, m.SchemaRelay, 'get_rows_by_element'),
    'valve': Resource(m.warning_valve, m.ValveSchema, 'get_rows_by_element', {'power': 'Power'}),
    'pressure_detector': Resource(m.detector_pressure, m.PressureSchema, rename={
        'pressure': 'Pressure', 'type_pressure': 'type_press', 'title_pressure': 'title_press'},
        link=m.type_pressure, link_fk='Datchik davleniya_id'),
    'dustiness_detector': Resource(m.detector_dustiness, m.DustinessSchema,
        link=m.type_dustiness, link_fk='Datchik zapilennosti_id'),
    'temp_detector': Resource(m.detector_temp, m.TempSchema, rename={'temp': 'Temp'},
        link=m.type_temp, link_fk='Datchik temp_id'),
    'so2_detector': Resource(m.detector_so2, m.SO2Schema,
        link=m.type_so2, link_fk='Datchik SO2_id'),
}
