"""Return and reduce concrete witnesses within the actually checked finite set."""

from ..agent_models import clone


def witness_order(witness):
    state = witness["state"]
    return (witness["period"], sum(state), tuple(state), witness["experiment_id"], tuple(map(tuple, witness["states"])))


class CounterexampleSearch:
    def find(self, report, *, limit=1):
        if type(limit) is not int or not 1 <= limit <= 10000:
            raise ValueError("Counterexample limit must be in [1,10000].")
        return sorted(self._witnesses(report), key=witness_order)[:limit]

    @staticmethod
    def _witnesses(report):
        sources = {source["experiment_id"]: source for source in report.tested_experiments}
        for row in report.difference_values:
            if row["status"] != "violated":
                continue
            source = sources[row["experiment_id"]]
            yield {**clone(row), "state": clone(row["states"][0]), "property_id": report.property_id,
                "model_id": report.model_id, "model_hash": source["model_hash"], "tolerance": report.tolerance,
                "model_parameters": clone(source["parameters"]), "demand_distribution": clone(source["demand_distribution"]),
                "horizon": source["horizon"], "source": clone(source["source"]),
                "code_provenance": clone(source["code_provenance"]),
                "minimality_scope": "ordered minimum among checked violating witnesses (period, inventory sum, lexicographic state); not a global model minimum"}

    def shrink(self, reports):
        candidates = (witness for report in reports for witness in self._witnesses(report))
        def key(witness):
            parameters = witness["model_parameters"]
            return (parameters.get("capacity", float("inf")), witness["horizon"],
                    sum(parameters.get("initial_inventory", ())), *witness_order(witness))
        result = min(candidates, key=key, default=None)
        if result is None:
            return None
        result = clone(result)
        result["minimality_scope"] = "minimum among checked witnesses ordered by capacity, horizon, initial inventory sum, period and state; no untested parameter reduction"
        return result
