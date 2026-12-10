from random import Random

from ..truthlog.contracts import Event, Weather


def build_snapshot(size, seed):
    if not 8 <= size <= 200000:
        raise ValueError('at least eight observations are needed')
    weather = (Weather.CLEAR, Weather.FOG, Weather.SNOW, Weather.RAIN)
    random = Random(seed)
    captures = []
    for index in range(size):
        epoch = 'reference' if index % 2 == 0 else 'shift'
        camera = 'north' if index % 3 else 'south'
        conditions = weather[(index // 2) % 4]
        detected = random.randrange(12) < (3 if conditions == Weather.CLEAR else 6)
        draw = random.randrange(18)
        actual = None if draw < 2 else draw < 7
        captures.append(Event('ridge', epoch, camera, index, conditions, detected, actual))
    return tuple(captures)


def scrambled(captures, seed):
    random = Random(seed)
    repeated = [frame for frame in captures if random.randrange(4) == 0]
    shuffled = [*captures, *repeated]
    random.shuffle(shuffled)
    return shuffled


def blind_audit(captures, seed, portions):
    random = Random(seed)
    for item in captures:
        if random.randrange(portions) == 0:
            yield Event(item.line, item.epoch, item.camera, item.frame, item.weather, item.detected, None)
        else:
            yield item