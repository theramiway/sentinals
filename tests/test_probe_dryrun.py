from sentinals.schemas import HttpProbeArgs
from sentinals.tools.http_probe import load_sentinel_config, execute_http_probe


def run_dry_test():
    config = load_sentinel_config("configs/sentinel.yaml")

    probes = [
        # 1. Valid order (should return 200)
        HttpProbeArgs(
            method="POST",
            path="/orders",
            payload={"item_id": "CONCERT-A", "quantity": 2},
            hypothesis="Baseline valid order under max limit.",
        ),
        # 2. RULE-02 test: quantity = 0 (mock_target enforces this -> should return 422)
        HttpProbeArgs(
            method="POST",
            path="/orders",
            payload={"item_id": "CONCERT-A", "quantity": 0},
            hypothesis="RULE-02: Quantity < 1 must fail with 422.",
        ),
        # 3. RULE-01 test: quantity = 5 (mock_target has a BUG -> returns 200 instead of 422!)
        HttpProbeArgs(
            method="POST",
            path="/orders",
            payload={"item_id": "CONCERT-A", "quantity": 5},
            hypothesis="RULE-01: Quantity > 4 must fail with 422.",
        ),
        # 4. RULE-03 test: EXPIRED50 coupon (mock_target has a BUG -> returns 200 instead of 422!)
        HttpProbeArgs(
            method="POST",
            path="/orders",
            payload={"item_id": "CONCERT-A", "quantity": 1, "coupon_code": "EXPIRED50"},
            hypothesis="RULE-03: Expired coupon must fail with 422.",
        ),
    ]

    for idx, probe in enumerate(probes, start=1):
        result = execute_http_probe(probe, config)
        print(f"Probe {idx} [{probe.hypothesis}] -> Status: {result.get('status_code')} | Body: {result.get('response_body')}")


if __name__ == "__main__":
    run_dry_test()