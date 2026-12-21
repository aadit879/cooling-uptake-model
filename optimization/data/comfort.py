"""EN 16798 thermal comfort standard definitions."""

COMFORT_CATEGORIES = {
    'I': {
        'name': 'High expectation (sensitive occupants)',
        'cooling_setpoint': 25.5,
        'description': 'Hospitals, elderly care',
    },
    'II': {
        'name': 'Normal expectation',
        'cooling_setpoint': 26.0,
        'description': 'Standard residential/office',
    },
    'III': {
        'name': 'Moderate expectation',
        'cooling_setpoint': 27.0,
        'description': 'Existing buildings, acceptable',
    },
}

DEFAULT_COMFORT_CATEGORY = 'II'
