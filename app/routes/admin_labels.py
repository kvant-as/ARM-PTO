TABLES = {
    "Предприятия и объекты": {
        "enterprises": "Предприятия",
        "organizations": "Организации",
        "boiler_houses": "Котельные",
        "boiler_units": "Котлоагрегаты",
        "heat_network_segments": "Участки тепловых сетей",
        "meters": "Приборы учёта",
        "pumps": "Насосы",
    },
    "Эксплуатация": {
        "boiler_fuels": "Топливо котлоагрегатов",
        "boiler_flushes": "Промывки",
        "boiler_performance_tests": "Режимно-наладочные испытания",
        "documents": "Документы",
    },
    "Модели оборудования": {
        "boiler_models": "Котлы",
        "burner_models": "Горелки",
        "combustion_controller_models": "Регуляторы горения",
        "deaerator_models": "Деаэраторы",
        "economizer_models": "Экономайзеры",
        "fuel_oil_heater_models": "Мазутоподогреватели",
        "meter_models": "Модели приборов учёта",
        "pump_models": "Модели насосов",
        "water_heater_models": "Водонагреватели",
        "water_treatment_system_models": "Системы водоподготовки",
    },
    "Справочники": {
        "agencies": "Ведомства",
        "territories": "Территории",
        "boiler_types": "Типы котлов",
        "energy_resource_types": "Виды энергоресурсов",
        "energy_types": "Виды энергии",
        "installation_locations": "Места установки",
        "installation_types": "Типы прокладки",
        "insulation_types": "Типы изоляции",
        "measurement_units": "Единицы измерения",
        "meter_types": "Типы приборов учёта",
        "pump_types": "Типы насосов",
        "reagents": "Реагенты",
    },
}

TITLES = {key: title for group in TABLES.values() for key, title in group.items()}

PLACEHOLDERS = {
    "id": "Уникальный числовой код",
    "name": "Введите название",
    "short_name": "Сокращённое название",
    "brand": "Марка с заводской таблички",
    "registration_number": "Например, А-012",
    "inventory_number": "Например, ИНВ-045",
    "commissioning_year": "Например, 2020",
    "postal_code": "Например, 210000",
    "locality": "Например, Витебск",
    "address": "Улица, дом, корпус",
    "contact_person": "Фамилия, имя, отчество",
    "phone_numbers": "Номер с кодом города или оператора",
    "bank_details": "Название банка и номер счёта",
    "unit": "Например, м³",
    "standard_unit": "Например, тыс. м³",
    "notes": "Дополнительные сведения",
}

NAME_EXAMPLES = {
    "enterprises": "Городские тепловые сети",
    "boiler_houses": "Котельная № 3",
    "territories": "Витебский район",
    "energy_resource_types": "Природный газ",
    "meter_types": "Счётчик тепла",
    "boiler_types": "Водогрейный котёл",
    "pump_types": "Сетевой насос",
}


def field_placeholder(column, kind):
    if column.name == "name" and column.table.name in NAME_EXAMPLES:
        return "Например, " + NAME_EXAMPLES[column.table.name]
    if kind == "decimal":
        return "Например, 12,5" if column.type.scale == 1 else "Например, 12,75"
    if column.name in PLACEHOLDERS:
        return PLACEHOLDERS[column.name]
    if kind == "integer":
        return "Числовой код" if column.name.endswith(("_id", "_code")) else "Целое число"
    return ""

# Fields outside the named sections stay in the main group, including new columns.
FORM_SECTIONS = {
    "enterprises": {
        "Адрес и контакты": ("postal_code", "locality", "address", "contact_person", "phone_numbers", "notes"),
    },
    "boiler_houses": {
        "Оборудование": ("water_heater_model_id", "economizer_model_id", "deaerator_model_id",
                         "fuel_oil_heater_model_id", "combustion_controller_model_id",
                         "water_treatment_system_model_id"),
        "Выработка и учёт": ("heat_output", "electricity_output", "connected_heat_load",
                             "meters_heat_for_heating", "meters_heat_for_hot_water", "is_mini_chp", "notes"),
    },
    "boiler_units": {
        "Тепловые характеристики": ("thermal_power_unit_id", "rated_thermal_power", "burner_id",
                                    "primary_thermal_efficiency", "backup_thermal_efficiency"),
        "Электрические характеристики": ("electrical_power_unit_id", "rated_electrical_power",
                                         "primary_electrical_efficiency", "backup_electrical_efficiency"),
    },
    "pumps": {
        "Характеристики": ("installed_power", "pump_count", "has_drive", "drive_count"),
    },
    "energy_resource_types": {
        "Единицы измерения и пересчёт": ("unit", "standard_unit", "coal_equivalent_factor",
                                         "standard_unit_conversion_factor"),
    },
}


def form_sections(name, columns):
    remaining = {column.name: column for column in columns}
    groups = {}
    for title, keys in FORM_SECTIONS.get(name, {}).items():
        groups[title] = [remaining.pop(key) for key in keys]
    return {"Основные сведения": list(remaining.values()), **groups}


LABELS = {
    "year": "Год",
    "short_name": "Краткое название", "use_short_name": "Выводить краткое название",
    "min_s": "Min_S", "city_code": "Код города", "district_code": "Код района",
    "secondary_city_code": "Дополнительный код города",
    "secondary_district_code": "Дополнительный код района",
    "is_regionally_subordinate": "Областное подчинение", "tracks_thermal_energy": "Учёт тепловой энергии",
    "id": "Код", "name": "Наименование", "brand": "Марка", "power": "Мощность",
    "filename": "Имя файла", "mime_type": "Тип файла (MIME)",
    "content": "Файл", "notes": "Примечание", "address": "Адрес",
    "is_selected": "Выбрано", "territory_id": "Код территории",
    "agency_id": "Код ведомства", "bank_details": "Банковские реквизиты",
    "postal_code": "Индекс", "locality": "Населённый пункт",
    "contact_person": "Контактное лицо", "phone_numbers": "Телефоны",
    "enterprise_id": "Предприятие", "registration_number": "Регистрационный номер",
    "heat_output": "Выработка тепловой энергии",
    "water_heater_model_id": "Водонагреватель", "economizer_model_id": "Экономайзер",
    "deaerator_model_id": "Деаэратор", "fuel_oil_heater_model_id": "Мазутоподогреватель",
    "meters_heat_for_heating": "Учёт тепла на отопление",
    "meters_heat_for_hot_water": "Учёт тепла на ГВС",
    "combustion_controller_model_id": "Регулятор горения",
    "installation_location_id": "Место установки",
    "water_treatment_system_model_id": "Система водоподготовки",
    "is_mini_chp": "Мини-ТЭЦ", "electricity_output": "Выработка электроэнергии",
    "connected_heat_load": "Присоединённая тепловая нагрузка",
    "unit": "Единица измерения", "coal_equivalent_factor": "Коэффициент пересчёта в условное топливо",
    "standard_unit": "Стандартная единица",
    "standard_unit_conversion_factor": "Коэффициент пересчёта в стандартные единицы",
    "is_boiler_furnace_fuel": "Котельно-печное топливо", "is_local": "Местный ресурс",
    "energy_type_id": "Вид энергии", "sort_order": "Порядок сортировки",
    "meter_type_id": "Тип прибора", "boiler_house_id": "Котельная",
    "boiler_type_id": "Тип котла", "boiler_model_id": "Модель котла",
    "inventory_number": "Инвентарный номер", "thermal_power_unit_id": "Код единицы тепловой мощности",
    "rated_thermal_power": "Номинальная тепловая мощность", "burner_id": "Код горелки",
    "primary_thermal_efficiency": "КПД по теплу (основное топливо)",
    "backup_thermal_efficiency": "КПД по теплу (резервное топливо)",
    "electrical_power_unit_id": "Код единицы электрической мощности",
    "rated_electrical_power": "Номинальная электрическая мощность",
    "primary_electrical_efficiency": "Электрический КПД (основное топливо)",
    "backup_electrical_efficiency": "Электрический КПД (резервное топливо)",
    "commissioning_year": "Год ввода", "number": "Номер", "length": "Длина",
    "pipe_diameter": "Диаметр трубы", "installation_type_id": "Тип прокладки",
    "insulation_type_id": "Тип изоляции", "meter_model_id": "Модель прибора",
    "verified_at": "Дата поверки", "quantity": "Количество", "pump_model_id": "Модель насоса",
    "pump_type_id": "Тип насоса", "installed_power": "Установленная мощность",
    "pump_count": "Количество насосов", "has_drive": "Наличие привода",
    "drive_count": "Количество приводов", "boiler_unit_id": "Котлоагрегат",
    "organization_id": "Организация", "flushed_at": "Дата промывки",
    "reagent_id": "Реагент", "is_boiler_flush": "Промывка котла",
    "fuel_type_id": "Вид топлива", "is_primary": "Основное топливо",
    "conducted_at": "Дата проведения", "test_fuel_consumption": "Расход топлива по РНИ",
    "actual_fuel_consumption": "Фактический расход топлива", "document_id": "Документ",
}
