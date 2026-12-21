from dataclasses import dataclass


@dataclass(frozen=True)
class Comfort:
    swipe: float = 1.25
    precision: float = .55
    speed: float = 1.7
    extension: float = .10
    hysteresis: float = .05
    grace_ms: float = 250
    smoothing_ms: float = 24
    prediction_ms: float = 9
    confidence: float = .65
    contact: float = .28
    release: float = .43
    ignored: tuple = ()
    contact_type: str = "Thumb to tip"
    noise: float = 0
    min_swipe: int = 75

    @classmethod
    def load(cls, settings):
        fields = {"Swipe distance in palm lengths": "swipe", "Slow movement multiplier": "precision",
                  "Fast movement multiplier": "speed", "Finger extension threshold": "extension",
                  "Finger hysteresis": "hysteresis", "Occlusion grace milliseconds": "grace_ms",
                  "Smoothing milliseconds": "smoothing_ms", "Prediction milliseconds": "prediction_ms",
                  "Minimum hand confidence": "confidence", "Pinch contact": "contact",
                  "Pinch release": "release"}
        if not isinstance(settings, dict) or settings.keys() - fields.keys():
            raise ValueError(f"Expected Comfort options from {list(fields)}")
        if any(type(v) not in (int, float) for v in settings.values()):
            raise ValueError("Comfort options must be numbers.")
        result = cls(**{fields[k]: v for k, v in settings.items()})
        if not (.1 <= result.swipe <= 3 and 0 < result.precision <= result.speed <= 5
                and 0 <= result.hysteresis < result.extension <= .5
                and 0 <= result.smoothing_ms <= 100 and 0 <= result.prediction_ms <= 40
                and .5 <= result.confidence <= 1 and .1 <= result.contact < result.release <= .9
                and 0 <= result.grace_ms <= 1000):
            raise ValueError("Invalid Comfort range. Check sensitivity, finger and occlusion thresholds.")
        return result
