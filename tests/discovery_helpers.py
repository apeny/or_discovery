from or_discovery.discovery.data import PropertyData


def surface(function, xs=range(3), ys=range(3), *, period=0, parameters=None):
    return PropertyData.from_samples({period: {(x, y): float(function(x, y)) for x in xs for y in ys}}, parameters=parameters)
