"""Concurrency load harness. Measures throughput + tail latency on our own side."""

import asyncio

import numpy as np


async def run_load(
    client,
    *,
    instances,
    truth,
    contract,
    tolerance,
    concurrency,
    window_s,
    batch_size,
    verify_fraction,
    seed
):
    """Fire sustained concurrent /predict traffic for `window_s` seconds.

    Requests draw random batches from a fixed (already perturbed) pool. A fraction
    are verified against `truth` so a service can't trade correctness for speed
    once load arrives.
    """
    loop = asyncio.get_event_loop()
    deadline = loop.time() + window_s
    rng = np.random.default_rng(seed)
    n = len(instances)

    latencies: list[float] = []
    sent = 0
    errors = 0
    checked = 0
    correct = 0

    async def worker(wseed):
        nonlocal sent, errors, checked, correct
        r = np.random.default_rng(wseed)
        while loop.time() < deadline:
            idx = r.integers(0, n, size=batch_size)
            batch = [instances[i] for i in idx]
            reply = await client.predict(contract.build_payload(batch))
            sent += 1
            if not reply.ok or reply.status != 200:
                errors += 1
                continue
            latencies.append(reply.elapsed)
            if r.random() < verify_fraction:
                try:
                    preds = contract.parse_predictions(
                        reply.json, [b["ID"] for b in batch]
                    )
                except Exception:
                    errors += 1
                    continue
                for b in batch:
                    checked += 1
                    if abs(preds[b["ID"]] - truth[b["ID"]]) <= tolerance:
                        correct += 1

    await asyncio.gather(
        *(worker(int(rng.integers(0, 2**31))) for _ in range(concurrency))
    )

    lat = np.array(latencies) if latencies else np.array([0.0])
    return {
        "requests": sent,
        "errors": errors,
        "error_rate": round(errors / sent, 6) if sent else 1.0,
        "throughput_rps": round(len(latencies) / window_s, 3),
        "p50_ms": round(float(np.percentile(lat, 50)) * 1000, 3),
        "p95_ms": round(float(np.percentile(lat, 95)) * 1000, 3),
        "p99_ms": round(float(np.percentile(lat, 99)) * 1000, 3),
        "correctness_under_load": round(correct / checked, 6) if checked else None,
        "checked_under_load": checked,
    }
