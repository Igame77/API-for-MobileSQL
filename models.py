from sqlalchemy import Table, Column, Integer, Float, MetaData, VARCHAR, Date, ForeignKey, DateTime
from pydantic import BaseModel
from datetime import date as date_
from datetime import datetime as datetime_

metadata_obj = MetaData()

warning_valve = Table(
    'Warning valve',
    metadata_obj,
    Column("id", Integer, primary_key=True),
    Column('Power', Float),
    Column('maxPressure', Float),
    Column('maxTemp', Integer),
)

warning_relay = Table(
    'Warning Relay',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('maxDust', Float),
    Column('maxConcentration', Float)
)

user_dev = Table(
    'user_dev',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('isValve', Integer),
    Column('isRelay', Integer),
    Column('Warning Relay_id', Integer, ForeignKey('Warning Relay.id')),
    Column('Warning valve_id', Integer, ForeignKey('Warning valve.id'))
)

sensor = Table(
    'sensor',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('accuracy', Float),
    Column('date', Date),
    Column('user_dev_id', Integer, ForeignKey('user_dev.id'))
)

absortion_tower = Table(
    'absortion tower',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('accuracy', Float)
)

ciclon = Table(
    'Ciclon',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('Pressure', Float),
    Column('Concentration', Float)
)

furn = Table(
    'Furn',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('loss', Float),
    Column('date_create', DateTime)
)

detector_temp = Table(
    'Datchik temp',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('Temp', Integer)
)

detector_so2 = Table(
    'Datchik SO2',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('maxConcentration', Float)
)

detector_pressure = Table(
    'Datchik davleniya',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('Pressure', Float),
    Column('maxLoss', Float)
)

detector_dustiness = Table(
    'Datchik zapilennosti',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('dustiness', Float),
    Column('energy', Float)
)

type_pressure = Table(
    'typePressure',
    metadata_obj,
    Column('Datchik davleniya_id', Integer, ForeignKey('Datchik davleniya.id')),
    Column('sensor_id', Integer, ForeignKey('sensor.id')),
    Column('type_press', VARCHAR(45)),
    Column('title_press', VARCHAR(100))
)

type_dustiness = Table(
    'typeDust',
    metadata_obj,
    Column('Datchik zapilennosti_id', Integer, ForeignKey('Datchik zapilennosti.id')),
    Column('sensor_id', Integer, ForeignKey('sensor.id')),
    Column('type_dustiness', VARCHAR(45))
)

type_temp = Table(
    'typeTemp',
    metadata_obj,
    Column('Datchik temp_id', Integer, ForeignKey('Datchik temp.id')),
    Column('sensor_id', Integer, ForeignKey('sensor.id')),
    Column('type_temp', VARCHAR(45)),
    Column('title_temp', VARCHAR(100))
)

type_so2 = Table(
    'typeSO2',
    metadata_obj,
    Column('Datchik SO2_id', Integer, ForeignKey('Datchik SO2.id')),
    Column('sensor_id', Integer, ForeignKey('sensor.id')),
    Column('type_so2', VARCHAR(45)),
    Column('title_so2', VARCHAR(100))
)

production_unit = Table(
    'Production_unit',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('absortion tower_id', Integer, ForeignKey('absortion tower.id')),
    Column('Ciclon_id', Integer, ForeignKey('Ciclon.id')),
    Column('Furn_id', Integer, ForeignKey('Furn.id')),
    Column('sensor_type_id', Integer, ForeignKey('sensor.id')),
    Column('description', VARCHAR(100)),
    Column('object', VARCHAR(45))
)

ore = Table(
    'Ore',
    metadata_obj,
    Column('id', Integer, primary_key=True),
    Column('weight', Float),
    Column('content', Float),
    Column('waste', Float),
    Column('Production_unit_id', Integer, ForeignKey('Production_unit.id'))
)

from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field

PositiveId = Annotated[int, Field(gt=0)]
NonNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
TypeName = Annotated[str, Field(min_length=1, max_length=45)]
Title = Annotated[str, Field(min_length=1, max_length=100)]


class InputSchema(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class OreSchema(InputSchema):
    weight: NonNegative
    content: NonNegative
    waste: NonNegative
    production_unit_id: PositiveId


class ProductionSchema(InputSchema):
    description: Title
    object_: TypeName
    absortion_tower_id: PositiveId
    ciclon_id: PositiveId
    furn_id: PositiveId
    sensor_id: PositiveId


class DustinessSchema(InputSchema):
    dustiness: NonNegative
    energy: NonNegative
    type_dustiness: TypeName
    sensor_id: PositiveId


class PressureSchema(InputSchema):
    pressure: float
    maxLoss: NonNegative
    type_pressure: TypeName
    title_pressure: Title
    sensor_id: PositiveId


class SO2Schema(InputSchema):
    maxConcentration: NonNegative
    type_so2: TypeName
    title_so2: Title
    sensor_id: PositiveId


class TempSchema(InputSchema):
    temp: int
    type_temp: TypeName
    title_temp: Title
    sensor_id: PositiveId


class FurnSchema(InputSchema):
    loss: NonNegative
    date_create: datetime_


class CiclonSchema(InputSchema):
    pressure: float
    concentration: NonNegative


class AbsortionSchema(InputSchema):
    accuracy: NonNegative


class SensorSchema(InputSchema):
    accuracy: NonNegative
    date: date_
    user_dev_id: PositiveId


class UserDevSchema(InputSchema):
    isValve: bool
    isRelay: bool
    warning_relay_id: PositiveId | None = None
    warning_valve_id: PositiveId | None = None


class SchemaRelay(InputSchema):
    maxDust: NonNegative
    maxConcentration: NonNegative


class ValveSchema(InputSchema):
    power: NonNegative
    maxPressure: NonNegative
    maxTemp: int
