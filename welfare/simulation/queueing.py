"""SimPy discrete-event queueing models. See welfare/simulation/__init__.py
for the scope caveat (these are generic simulated processes, not a real
institutional system) and for what each function below models.
"""
import math
from dataclasses import dataclass, field

import numpy as np
import simpy


@dataclass
class QueueResult:
    mean_wait: float           # mean time a customer spends queued before service starts
    mean_sojourn: float        # mean wait + service time (time in system)
    mean_queue_length: float   # time-average number waiting (not in service)
    mean_in_system: float      # time-average number in the station (waiting + in service)
    utilization: float         # fraction of server-time busy (L_in_service / servers)
    throughput: float          # completions per unit time, post-warmup
    n_arrivals: int
    n_completions: int
    max_queue_length: int
    theoretical: dict = field(default_factory=dict)  # closed-form comparison, if one exists


def erlang_c(arrival_rate, service_rate, servers):
    """Erlang-C formulas for M/M/c: returns (Wq, W, Lq, L, rho). Exact, not a
    simulation -- used both as the simulator's theoretical reference and
    standalone when only steady-state numbers (no sample paths) are needed.
    """
    c = servers
    a = arrival_rate / service_rate  # offered load (erlangs)
    rho = a / c
    if rho >= 1:
        raise ValueError(f"unstable queue: rho={rho:.3f} >= 1 (arrival_rate must be < servers*service_rate)")
    terms = [a ** k / math.factorial(k) for k in range(c)]
    erlang_b_denom_tail = a ** c / math.factorial(c)
    p0 = 1.0 / (sum(terms) + erlang_b_denom_tail / (1 - rho))
    p_wait = erlang_b_denom_tail * p0 / (1 - rho)  # probability an arrival must queue
    wq = p_wait / (c * service_rate - arrival_rate)
    w = wq + 1 / service_rate
    lq = arrival_rate * wq
    l = arrival_rate * w
    return dict(Wq=wq, W=w, Lq=lq, L=l, rho=rho, P_wait=p_wait)


def _run_station(env, arrival_process, service_time_sampler, servers, sim_time, warmup, rng):
    resource = simpy.Resource(env, capacity=servers)
    waits, sojourns = [], []
    queue_len_area, in_system_area = 0.0, 0.0
    last_t = 0.0
    queue_len, in_system = 0, 0
    max_queue_len = 0
    n_arrivals = 0
    n_completions = 0
    completions_post_warmup = 0

    def accumulate(now):
        nonlocal queue_len_area, in_system_area, last_t
        dt = now - last_t
        if last_t >= warmup:
            queue_len_area += queue_len * dt
            in_system_area += in_system * dt
        last_t = now

    def customer(arrive_at):
        nonlocal queue_len, in_system, n_completions, completions_post_warmup
        accumulate(arrive_at)
        queue_len += 1
        in_system += 1
        with resource.request() as req:
            yield req
            service_start = env.now
            accumulate(service_start)
            queue_len -= 1
            service_time = service_time_sampler(rng)
            yield env.timeout(service_time)
            done = env.now
            accumulate(done)
            in_system -= 1
            n_completions += 1
            if arrive_at >= warmup:
                waits.append(service_start - arrive_at)
                sojourns.append(done - arrive_at)
                completions_post_warmup += 1

    def arrivals():
        nonlocal n_arrivals, max_queue_len
        for arrive_at in arrival_process():
            if arrive_at > sim_time:
                return
            yield env.timeout(max(0.0, arrive_at - env.now))
            n_arrivals += 1
            max_queue_len = max(max_queue_len, queue_len + 1)
            env.process(customer(arrive_at))

    env.process(arrivals())
    env.run(until=sim_time)
    accumulate(sim_time)
    measured = max(sim_time - warmup, 1e-9)
    busy_area = in_system_area - queue_len_area  # time-area with someone IN SERVICE
    return QueueResult(
        mean_wait=float(np.mean(waits)) if waits else 0.0,
        mean_sojourn=float(np.mean(sojourns)) if sojourns else 0.0,
        mean_queue_length=queue_len_area / measured,
        mean_in_system=in_system_area / measured,
        utilization=busy_area / measured / servers,
        throughput=completions_post_warmup / measured,
        n_arrivals=n_arrivals,
        n_completions=n_completions,
        max_queue_length=max_queue_len,
    )


def _poisson_arrivals(rng, rate, sim_time):
    def gen():
        t = 0.0
        while t <= sim_time:
            t += rng.exponential(1.0 / rate)
            yield t
    return gen


def mm1(arrival_rate, service_rate, sim_time, warmup=0.0, seed=0):
    """Single-server M/M/1 queue. Requires arrival_rate < service_rate."""
    if arrival_rate >= service_rate:
        raise ValueError("unstable queue: arrival_rate must be < service_rate")
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    result = _run_station(env, _poisson_arrivals(rng, arrival_rate, sim_time),
                           lambda rng: rng.exponential(1.0 / service_rate), 1, sim_time, warmup, rng)
    rho = arrival_rate / service_rate
    result.theoretical = dict(Wq=rho / (service_rate - arrival_rate), W=1 / (service_rate - arrival_rate),
                               Lq=rho ** 2 / (1 - rho), L=rho / (1 - rho), rho=rho)
    return result


def mmc(arrival_rate, service_rate, servers, sim_time, warmup=0.0, seed=0):
    """Multi-server M/M/c queue with a shared FIFO queue feeding `servers`
    identical exponential servers. Cross-checked against Erlang-C.
    """
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    result = _run_station(env, _poisson_arrivals(rng, arrival_rate, sim_time),
                           lambda rng: rng.exponential(1.0 / service_rate), servers, sim_time, warmup, rng)
    result.theoretical = erlang_c(arrival_rate, service_rate, servers)
    return result


def general_service(arrival_rate, service_time_sampler, servers, sim_time, warmup=0.0, seed=0,
                     service_mean=None, service_m2=None):
    """M/G/c: Poisson arrivals, an arbitrary service-time sampler(rng)->float
    (e.g. deterministic, uniform, lognormal). For the c=1 case, if
    `service_mean` and `service_m2` (second moment, E[S^2]) are supplied, the
    Pollaczek-Khinchine formula gives an exact theoretical Wq to compare
    against (otherwise `theoretical` is left empty -- no general closed form
    exists for c>1 or without known service moments).
    """
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    result = _run_station(env, _poisson_arrivals(rng, arrival_rate, sim_time),
                           service_time_sampler, servers, sim_time, warmup, rng)
    if servers == 1 and service_mean is not None and service_m2 is not None:
        rho = arrival_rate * service_mean
        if rho < 1:
            variance = service_m2 - service_mean ** 2
            wq = arrival_rate * (variance + service_mean ** 2) / (2 * (1 - rho))  # Pollaczek-Khinchine
            result.theoretical = dict(Wq=wq, W=wq + service_mean, rho=rho)
    return result


def variable_arrival(rate_fn, rate_upper_bound, service_time_sampler, servers, sim_time, warmup=0.0, seed=0):
    """Non-homogeneous Poisson arrivals via Lewis-Shedler thinning: generate
    candidate arrivals at the constant `rate_upper_bound` (>= rate_fn(t) for
    all t in [0, sim_time]), keep each candidate at time t independently with
    probability rate_fn(t)/rate_upper_bound. No closed-form comparison exists
    for a time-varying arrival rate, so `theoretical` is left empty; this is
    for observing how a time-of-day-style demand peak shifts the bottleneck.
    """
    rng = np.random.default_rng(seed)

    def arrivals():
        t = 0.0
        while t <= sim_time:
            t += rng.exponential(1.0 / rate_upper_bound)
            if t <= sim_time and rng.random() < rate_fn(t) / rate_upper_bound:
                yield t
    env = simpy.Environment()
    return _run_station(env, arrivals, service_time_sampler, servers, sim_time, warmup, rng)


PIPELINE_STAGES = ("reception", "validation", "assignment", "service", "resolution")


def administrative_pipeline(arrival_rate, stage_service_rates, stage_servers, sim_time, warmup=0.0, seed=0):
    """Five-stage tandem queueing network: a case arrives, waits for and is
    served by stage 1 (reception), then immediately joins stage 2's queue
    (validation), and so on through resolution -- a serial administrative
    pipeline, not five independent queues. `stage_service_rates` and
    `stage_servers` are length-5 sequences, one entry per PIPELINE_STAGES
    stage. Returns a dict with one QueueResult-like record per stage (each
    tagged with that stage's own local Erlang-C theoretical reference, valid
    because each stage's own arrival process -- while not exactly Poisson
    once reshaped by upstream queueing -- is compared only to its own
    SIMULATED utilization/throughput, which remain exact regardless) plus
    'end_to_end_sojourn' (reception arrival to resolution completion) and
    'bottleneck' (the stage with the highest utilization).
    """
    if len(stage_service_rates) != 5 or len(stage_servers) != 5:
        raise ValueError("need exactly 5 stage service rates/servers, matching PIPELINE_STAGES")
    rng = np.random.default_rng(seed)
    env = simpy.Environment()
    resources = [simpy.Resource(env, capacity=c) for c in stage_servers]
    stage_stats = [dict(wait_area=0.0, busy_area=0.0, last_t=0.0, in_service=0, queue=0,
                         waits=[], completions=0) for _ in range(5)]
    end_to_end = []
    n_arrivals = 0

    def accumulate(i, now):
        st = stage_stats[i]
        dt = now - st["last_t"]
        if st["last_t"] >= warmup:
            st["wait_area"] += st["queue"] * dt
            st["busy_area"] += st["in_service"] * dt
        st["last_t"] = now

    def case(arrive_at):
        for i in range(5):
            st = stage_stats[i]
            stage_arrival = env.now  # when this case joins stage i's queue
            accumulate(i, stage_arrival)
            st["queue"] += 1
            with resources[i].request() as req:
                yield req
                service_start = env.now
                accumulate(i, service_start)
                st["queue"] -= 1
                st["in_service"] += 1
                yield env.timeout(rng.exponential(1.0 / stage_service_rates[i]))
                accumulate(i, env.now)
                st["in_service"] -= 1
                st["completions"] += 1
                if arrive_at >= warmup:
                    st["waits"].append(service_start - stage_arrival)
        if arrive_at >= warmup:
            end_to_end.append(env.now - arrive_at)

    def arrivals():
        nonlocal n_arrivals
        t = 0.0
        while t <= sim_time:
            t += rng.exponential(1.0 / arrival_rate)
            if t > sim_time:
                return
            yield env.timeout(max(0.0, t - env.now))
            n_arrivals += 1
            env.process(case(t))

    env.process(arrivals())
    env.run(until=sim_time)
    for i in range(5):
        accumulate(i, sim_time)

    measured = max(sim_time - warmup, 1e-9)
    stages = {}
    for i, name in enumerate(PIPELINE_STAGES):
        st = stage_stats[i]
        c = stage_servers[i]
        util = st["busy_area"] / measured / c
        theoretical = {}
        try:
            theoretical = erlang_c(arrival_rate, stage_service_rates[i], c)
        except ValueError:
            pass  # this stage alone would be unstable at the raw external arrival rate; informational only
        stages[name] = dict(
            mean_wait=float(np.mean(st["waits"])) if st["waits"] else 0.0,
            mean_queue_length=st["wait_area"] / measured,
            utilization=util,
            throughput=st["completions"] / measured,
            servers=c,
            theoretical=theoretical,
        )
    bottleneck = max(stages, key=lambda name: stages[name]["utilization"])
    return dict(stages=stages, end_to_end_sojourn=float(np.mean(end_to_end)) if end_to_end else 0.0,
                n_arrivals=n_arrivals, bottleneck=bottleneck)
