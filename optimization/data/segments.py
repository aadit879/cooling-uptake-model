"""Income segment definitions."""

SEGMENTS = {
    'high': {
        'name': 'High Income',
        'discount_rate': 0.03,  # Long-term thinker
        'penalty': 50,          # High value of comfort (€/hour)
    },
    'mid': {
        'name': 'Middle Income',
        'discount_rate': 0.07,
        'penalty': 10,          # Moderate value of comfort
    },
    'low': {
        'name': 'Low Income',
        'discount_rate': 0.15,  # Needs quick payback
        'penalty': 0.5,         # Cannot prioritize comfort (budget constraint)
    },
}
