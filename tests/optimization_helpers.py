def inventory_spec(**changes):
    values = {
        "capacity": 1, "horizon": 2, "initial_inventory": [0, 0],
        "order_cost": [0.1, 0.1], "holding_cost": [1.0, 1.0],
        "lost_sales_cost": [4.0, 2.0], "terminal_inventory_cost": [0.0, 0.0],
        "demand": [{"family": "binomial", "n": 1, "p": 0.5}, {"family": "binomial", "n": 1, "p": 0.5}],
    }
    values.update(changes)
    return values
