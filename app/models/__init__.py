from app.extensions import db

from .agency import Agency
from .boiler_flush import BoilerFlush
from .boiler_fuel import BoilerFuel
from .boiler_house import BoilerHouse
from .boiler_model import BoilerModel
from .boiler_performance_test import BoilerPerformanceTest
from .boiler_type import BoilerType
from .boiler_unit import BoilerUnit
from .burner_model import BurnerModel
from .combustion_controller import CombustionControllerModel
from .deaerator import DeaeratorModel
from .document import Document
from .duplicate_keys import register_unique_indexes
from .economizer import EconomizerModel
from .energy_resource_type import EnergyResourceType
from .energy_type import EnergyType
from .enterprise import Enterprise
from .fuel_oil_heater import FuelOilHeaterModel
from .heat_network_segment import HeatNetworkSegment
from .installation_location import InstallationLocation
from .installation_type import InstallationType
from .insulation_type import InsulationType
from .measurement_unit import MeasurementUnit
from .meter import Meter
from .meter_model import MeterModel
from .meter_type import MeterType
from .organization import Organization
from .pump import Pump
from .pump_model import PumpModel
from .pump_type import PumpType
from .reagent import Reagent
from .territory import Territory
from .water_heater import WaterHeaterModel
from .water_treatment import WaterTreatmentSystemModel

register_unique_indexes(db.metadata)

__all__ = [
    "Agency",
    "BoilerFlush",
    "BoilerFuel",
    "BoilerHouse",
    "BoilerModel",
    "BoilerPerformanceTest",
    "BoilerType",
    "BoilerUnit",
    "BurnerModel",
    "CombustionControllerModel",
    "DeaeratorModel",
    "Document",
    "EconomizerModel",
    "EnergyResourceType",
    "EnergyType",
    "Enterprise",
    "FuelOilHeaterModel",
    "HeatNetworkSegment",
    "InstallationLocation",
    "InstallationType",
    "InsulationType",
    "MeasurementUnit",
    "Meter",
    "MeterModel",
    "MeterType",
    "Organization",
    "Pump",
    "PumpModel",
    "PumpType",
    "Reagent",
    "Territory",
    "WaterHeaterModel",
    "WaterTreatmentSystemModel",
]
