from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import product
from random import random
from typing import Callable


@dataclass(frozen=True)
class Action:
    name: str
    calories: int
    protein: int
    cost: int


@dataclass(frozen=True)
class State:
    calories: int
    protein: int
    spent: int


# CO1: state-space model with actions, transitions, goal, cost, and constraints.
def co1_problem_formulation() -> dict:
    start = State(calories=0, protein=0, spent=0)
    goal = {"min_calories": 700, "min_protein": 30}
    constraints = {"max_budget": 220}
    actions = [
        Action("Rice Bowl", calories=300, protein=6, cost=60),
        Action("Paneer Curry", calories=260, protein=14, cost=90),
        Action("Curd", calories=120, protein=6, cost=35),
        Action("Sweet", calories=180, protein=2, cost=30),
        Action("Dal", calories=210, protein=10, cost=55),
    ]

    trace = []
    state = start
    for action in [actions[0], actions[1], actions[2]]:
        nxt = State(
            calories=state.calories + action.calories,
            protein=state.protein + action.protein,
            spent=state.spent + action.cost,
        )
        trace.append(
            {
                "action": action.name,
                "from": state.__dict__,
                "to": nxt.__dict__,
            }
        )
        state = nxt

    is_goal = (
        state.calories >= goal["min_calories"]
        and state.protein >= goal["min_protein"]
        and state.spent <= constraints["max_budget"]
    )

    return {
        "start_state": start.__dict__,
        "goal": goal,
        "constraints": constraints,
        "actions": [action.__dict__ for action in actions],
        "trace": trace,
        "goal_reached": is_goal,
    }


def _path_cost(path: list[str], graph: dict[str, dict[str, int]]) -> int:
    if len(path) <= 1:
        return 0
    total = 0
    for left, right in zip(path[:-1], path[1:]):
        total += graph[left][right]
    return total


def _reconstruct(parent: dict[str, str | None], node: str) -> list[str]:
    path = []
    cur: str | None = node
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    return list(reversed(path))


def _bfs(graph: dict[str, dict[str, int]], start: str, goal: str) -> dict:
    queue = [start]
    parent: dict[str, str | None] = {start: None}
    expanded = 0
    while queue:
        node = queue.pop(0)
        expanded += 1
        if node == goal:
            path = _reconstruct(parent, node)
            return {"path": path, "cost": _path_cost(path, graph), "expanded": expanded}
        for nxt in graph[node]:
            if nxt not in parent:
                parent[nxt] = node
                queue.append(nxt)
    return {"path": [], "cost": 0, "expanded": expanded}


def _dfs(graph: dict[str, dict[str, int]], start: str, goal: str) -> dict:
    stack = [start]
    parent: dict[str, str | None] = {start: None}
    expanded = 0
    while stack:
        node = stack.pop()
        expanded += 1
        if node == goal:
            path = _reconstruct(parent, node)
            return {"path": path, "cost": _path_cost(path, graph), "expanded": expanded}
        for nxt in reversed(list(graph[node].keys())):
            if nxt not in parent:
                parent[nxt] = node
                stack.append(nxt)
    return {"path": [], "cost": 0, "expanded": expanded}


def _ucs(graph: dict[str, dict[str, int]], start: str, goal: str) -> dict:
    heap = [(0, start)]
    parent: dict[str, str | None] = {start: None}
    dist = {start: 0}
    expanded = 0
    while heap:
        cost, node = heappop(heap)
        if cost > dist[node]:
            continue
        expanded += 1
        if node == goal:
            path = _reconstruct(parent, node)
            return {"path": path, "cost": cost, "expanded": expanded}
        for nxt, edge_cost in graph[node].items():
            new_cost = cost + edge_cost
            if nxt not in dist or new_cost < dist[nxt]:
                dist[nxt] = new_cost
                parent[nxt] = node
                heappush(heap, (new_cost, nxt))
    return {"path": [], "cost": 0, "expanded": expanded}


def _greedy(graph: dict[str, dict[str, int]], start: str, goal: str, h: dict[str, int]) -> dict:
    heap = [(h[start], start)]
    parent: dict[str, str | None] = {start: None}
    seen = {start}
    expanded = 0
    while heap:
        _, node = heappop(heap)
        expanded += 1
        if node == goal:
            path = _reconstruct(parent, node)
            return {"path": path, "cost": _path_cost(path, graph), "expanded": expanded}
        for nxt in graph[node]:
            if nxt not in seen:
                seen.add(nxt)
                parent[nxt] = node
                heappush(heap, (h[nxt], nxt))
    return {"path": [], "cost": 0, "expanded": expanded}


def _astar(graph: dict[str, dict[str, int]], start: str, goal: str, h: dict[str, int]) -> dict:
    heap = [(h[start], 0, start)]
    parent: dict[str, str | None] = {start: None}
    g_score = {start: 0}
    expanded = 0
    while heap:
        _, g_cost, node = heappop(heap)
        if g_cost > g_score[node]:
            continue
        expanded += 1
        if node == goal:
            path = _reconstruct(parent, node)
            return {"path": path, "cost": g_cost, "expanded": expanded}
        for nxt, edge_cost in graph[node].items():
            new_g = g_cost + edge_cost
            if nxt not in g_score or new_g < g_score[nxt]:
                g_score[nxt] = new_g
                parent[nxt] = node
                heappush(heap, (new_g + h[nxt], new_g, nxt))
    return {"path": [], "cost": 0, "expanded": expanded}


def _heuristic_checks(graph: dict[str, dict[str, int]], h: dict[str, int], goal: str) -> dict:
    # CO2: heuristic admissibility check using true shortest distances from UCS.
    true_costs = {}
    for node in graph:
        true_costs[node] = _ucs(graph, node, goal)["cost"] if node != goal else 0

    admissible = all(h[node] <= true_costs[node] for node in graph)

    # CO2: consistency check using triangle inequality h(n) <= c(n,n') + h(n').
    consistent = True
    for node, edges in graph.items():
        for nxt, edge_cost in edges.items():
            if h[node] > edge_cost + h[nxt]:
                consistent = False
                break

    return {
        "admissible": admissible,
        "consistent": consistent,
        "true_costs": true_costs,
    }


# CO2: BFS/DFS/UCS/A*/Greedy comparison using path cost and expanded nodes.
def co2_search_comparison() -> dict:
    graph = {
        "Home": {"Market": 2, "Cafe": 4},
        "Market": {"Kitchen": 3, "Cafe": 1},
        "Cafe": {"Kitchen": 2, "Store": 3},
        "Store": {"Kitchen": 2},
        "Kitchen": {},
    }
    heuristic = {
        "Home": 4,
        "Market": 3,
        "Cafe": 2,
        "Store": 1,
        "Kitchen": 0,
    }
    start = "Home"
    goal = "Kitchen"

    results = {
        "BFS": _bfs(graph, start, goal),
        "DFS": _dfs(graph, start, goal),
        "UCS": _ucs(graph, start, goal),
        "Greedy": _greedy(graph, start, goal, heuristic),
        "A*": _astar(graph, start, goal, heuristic),
    }

    heuristic_report = _heuristic_checks(graph, heuristic, goal)

    return {
        "graph": graph,
        "heuristic": heuristic,
        "heuristic_report": heuristic_report,
        "algorithm_results": results,
    }


def _constraint_ok(var: str, value: str, assignment: dict[str, str], neighbors: dict[str, set[str]]) -> bool:
    for other in neighbors[var]:
        if other in assignment and assignment[other] == value:
            return False
    return True


def _select_unassigned(
    variables: list[str],
    assignment: dict[str, str],
    domains: dict[str, list[str]],
    neighbors: dict[str, set[str]],
) -> str:
    unassigned = [v for v in variables if v not in assignment]
    # CO3: MRV with degree tie-break for variable selection.
    unassigned.sort(key=lambda v: (len(domains[v]), -len(neighbors[v])))
    return unassigned[0]


def _order_values(
    var: str,
    assignment: dict[str, str],
    domains: dict[str, list[str]],
    neighbors: dict[str, set[str]],
) -> list[str]:
    # CO3: LCV ordering to try least-conflicting values first.
    def conflicts(value: str) -> int:
        count = 0
        for other in neighbors[var]:
            if other in assignment:
                continue
            count += sum(1 for val in domains[other] if val == value)
        return count

    return sorted(domains[var], key=conflicts)


def _forward_check(
    var: str,
    value: str,
    domains: dict[str, list[str]],
    assignment: dict[str, str],
    neighbors: dict[str, set[str]],
) -> tuple[bool, dict[str, list[str]]]:
    # CO3: forward-check propagation after each assignment.
    new_domains = {k: list(v) for k, v in domains.items()}
    for other in neighbors[var]:
        if other in assignment:
            continue
        if value in new_domains[other]:
            new_domains[other].remove(value)
            if not new_domains[other]:
                return False, new_domains
    return True, new_domains


# CO3: scheduling/resource CSP with backtracking + MRV/degree/LCV + propagation.
def co3_csp_schedule() -> dict:
    variables = ["Breakfast", "Lunch", "Dinner", "Snack"]
    domains = {
        "Breakfast": ["Anita", "Rohit", "Meera"],
        "Lunch": ["Anita", "Rohit", "Meera"],
        "Dinner": ["Anita", "Rohit", "Meera"],
        "Snack": ["Anita", "Rohit", "Meera"],
    }
    neighbors = {
        "Breakfast": {"Lunch", "Snack"},
        "Lunch": {"Breakfast", "Dinner", "Snack"},
        "Dinner": {"Lunch", "Snack"},
        "Snack": {"Breakfast", "Lunch", "Dinner"},
    }

    stats = {"nodes": 0, "backtracks": 0}

    def backtrack(assignment: dict[str, str], active_domains: dict[str, list[str]]) -> dict[str, str] | None:
        if len(assignment) == len(variables):
            return assignment

        stats["nodes"] += 1
        var = _select_unassigned(variables, assignment, active_domains, neighbors)

        for value in _order_values(var, assignment, active_domains, neighbors):
            if not _constraint_ok(var, value, assignment, neighbors):
                continue

            next_assignment = dict(assignment)
            next_assignment[var] = value
            ok, reduced_domains = _forward_check(var, value, active_domains, next_assignment, neighbors)
            if ok:
                solved = backtrack(next_assignment, reduced_domains)
                if solved is not None:
                    return solved

        stats["backtracks"] += 1
        return None

    solution = backtrack({}, domains)
    quality = "high" if solution and stats["backtracks"] <= 2 else "medium"

    return {
        "variables": variables,
        "domains": domains,
        "solution": solution,
        "stats": stats,
        "solution_quality": quality,
    }


def _minimax(
    node: str,
    tree: dict[str, list[str]],
    utility: dict[str, int],
    maximizing: bool,
    stats: dict[str, int],
) -> int:
    if node not in tree:
        stats["evaluated"] += 1
        return utility[node]

    if maximizing:
        return max(_minimax(child, tree, utility, False, stats) for child in tree[node])
    return min(_minimax(child, tree, utility, True, stats) for child in tree[node])


def _alphabeta(
    node: str,
    tree: dict[str, list[str]],
    utility: dict[str, int],
    maximizing: bool,
    alpha: int,
    beta: int,
    stats: dict[str, int],
) -> int:
    if node not in tree:
        stats["evaluated"] += 1
        return utility[node]

    if maximizing:
        value = -10**9
        for child in tree[node]:
            value = max(value, _alphabeta(child, tree, utility, False, alpha, beta, stats))
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value

    value = 10**9
    for child in tree[node]:
        value = min(value, _alphabeta(child, tree, utility, True, alpha, beta, stats))
        beta = min(beta, value)
        if alpha >= beta:
            break
    return value


def _best_action(
    root: str,
    tree: dict[str, list[str]],
    scorer: Callable[[str, dict[str, int]], int],
) -> tuple[str, int, int]:
    best_move = ""
    best_value = -10**9
    total_evaluated = 0
    for child in tree[root]:
        local_stats = {"evaluated": 0}
        value = scorer(child, local_stats)
        total_evaluated += local_stats["evaluated"]
        if value > best_value:
            best_value = value
            best_move = child
    return best_move, best_value, total_evaluated


# CO4: minimax and alpha-beta for adversarial choice + utility policy.
def co4_decision_agents() -> dict:
    tree = {
        "Start": ["BalancedPlan", "FastFoodPlan"],
        "BalancedPlan": ["B1", "B2"],
        "FastFoodPlan": ["F1", "F2"],
        "B1": ["B1a", "B1b"],
        "B2": ["B2a", "B2b"],
        "F1": ["F1a", "F1b"],
        "F2": ["F2a", "F2b"],
    }
    utility = {
        "B1a": 9,
        "B1b": 7,
        "B2a": 8,
        "B2b": 6,
        "F1a": 4,
        "F1b": 3,
        "F2a": 5,
        "F2b": 2,
    }

    minimax_move, minimax_value, minimax_nodes = _best_action(
        "Start",
        tree,
        lambda child, s: _minimax(child, tree, utility, False, s),
    )
    alpha_move, alpha_value, alpha_nodes = _best_action(
        "Start",
        tree,
        lambda child, s: _alphabeta(child, tree, utility, False, -10**9, 10**9, s),
    )

    policy_actions = {
        "ChooseHomeCooked": {"reward": 8, "time_penalty": 2},
        "ChooseOutsideFood": {"reward": 5, "time_penalty": 0},
        "SkipMeal": {"reward": 1, "time_penalty": 0},
    }
    utilities = {
        action: values["reward"] - 0.8 * values["time_penalty"]
        for action, values in policy_actions.items()
    }
    policy_choice = max(utilities, key=utilities.get)

    return {
        "minimax": {
            "best_move": minimax_move,
            "value": minimax_value,
            "nodes_evaluated": minimax_nodes,
        },
        "alpha_beta": {
            "best_move": alpha_move,
            "value": alpha_value,
            "nodes_evaluated": alpha_nodes,
            "pruning_gain": minimax_nodes - alpha_nodes,
        },
        "utility_policy": {
            "action_utilities": utilities,
            "selected_action": policy_choice,
        },
        "failure_modes": [
            "depth limit can miss long-term better plans",
            "wrong utility design can bias unhealthy choices",
        ],
    }


def _joint_prob(assignment: dict[str, bool], bn: dict[str, dict]) -> float:
    prob = 1.0
    for var, spec in bn.items():
        parents = spec["parents"]
        if not parents:
            p_true = spec["cpt"][()]
        else:
            key = tuple(assignment[parent] for parent in parents)
            p_true = spec["cpt"][key]
        prob *= p_true if assignment[var] else (1 - p_true)
    return prob


def _enumeration_ask(query: str, evidence: dict[str, bool], bn: dict[str, dict]) -> float:
    hidden = [var for var in bn if var != query and var not in evidence]

    totals = {True: 0.0, False: 0.0}
    for q_val in [True, False]:
        total = 0.0
        for values in product([False, True], repeat=len(hidden)):
            assign = dict(evidence)
            assign[query] = q_val
            for var, val in zip(hidden, values):
                assign[var] = val
            total += _joint_prob(assign, bn)
        totals[q_val] = total

    norm = totals[True] + totals[False]
    return totals[True] / norm if norm else 0.0


def _likelihood_weighting(
    query: str,
    evidence: dict[str, bool],
    bn: dict[str, dict],
    samples: int = 1200,
) -> float:
    weighted_true = 0.0
    weighted_total = 0.0

    ordered_vars = list(bn.keys())
    for _ in range(samples):
        sample = {}
        weight = 1.0
        for var in ordered_vars:
            spec = bn[var]
            parents = spec["parents"]
            if not parents:
                p_true = spec["cpt"][()]
            else:
                key = tuple(sample[parent] for parent in parents)
                p_true = spec["cpt"][key]

            if var in evidence:
                sample[var] = evidence[var]
                weight *= p_true if evidence[var] else (1 - p_true)
            else:
                sample[var] = random() < p_true

        weighted_total += weight
        if sample[query]:
            weighted_true += weight

    return weighted_true / weighted_total if weighted_total else 0.0


def _hmm_filtering(observations: list[bool]) -> list[dict[str, float]]:
    # states: H=Hydrated, D=Dehydrated
    transition = {
        "H": {"H": 0.8, "D": 0.2},
        "D": {"H": 0.3, "D": 0.7},
    }
    emission = {
        "H": {True: 0.2, False: 0.8},
        "D": {True: 0.75, False: 0.25},
    }
    belief = {"H": 0.6, "D": 0.4}
    timeline = []

    for obs in observations:
        pred_h = belief["H"] * transition["H"]["H"] + belief["D"] * transition["D"]["H"]
        pred_d = belief["H"] * transition["H"]["D"] + belief["D"] * transition["D"]["D"]

        un_h = emission["H"][obs] * pred_h
        un_d = emission["D"][obs] * pred_d
        z = un_h + un_d
        belief = {"H": un_h / z, "D": un_d / z}
        timeline.append({"obs_thirsty": obs, "hydrated": round(belief["H"], 4), "dehydrated": round(belief["D"], 4)})

    return timeline


# CO5: Bayesian inference + sampling + Markov filtering for uncertainty tracking.
def co5_uncertainty_models() -> dict:
    bn = {
        "LowWaterIntake": {
            "parents": [],
            "cpt": {(): 0.35},
        },
        "HotWeather": {
            "parents": [],
            "cpt": {(): 0.4},
        },
        "Dehydrated": {
            "parents": ["LowWaterIntake", "HotWeather"],
            "cpt": {
                (False, False): 0.05,
                (False, True): 0.25,
                (True, False): 0.55,
                (True, True): 0.82,
            },
        },
        "Headache": {
            "parents": ["Dehydrated"],
            "cpt": {
                (False,): 0.15,
                (True,): 0.7,
            },
        },
    }

    evidence = {"Headache": True, "HotWeather": True}
    exact = _enumeration_ask("Dehydrated", evidence, bn)
    sampled = _likelihood_weighting("Dehydrated", evidence, bn)

    markov_timeline = _hmm_filtering([True, True, False, True])

    return {
        "bayesian_network_query": {
            "query": "P(Dehydrated | Headache=True, HotWeather=True)",
            "exact_inference": round(exact, 4),
            "sampling_estimate": round(sampled, 4),
        },
        "markov_tracking": markov_timeline,
    }


# CO1 in app flow: compact state-vs-goal gap for daily tracking.
def co1_daily_state_summary(totals: dict[str, float], targets: dict[str, float]) -> dict[str, float]:
    calorie_gap = float(targets.get("daily_calories", 0)) - float(totals.get("calories", 0))
    protein_gap = float(targets.get("daily_protein", 0)) - float(totals.get("protein", 0))
    return {
        "calorie_gap": round(calorie_gap, 2),
        "protein_gap": round(protein_gap, 2),
        "goal_satisfied": calorie_gap <= 200 and protein_gap <= 10,
    }


# CO2 in app flow: heuristic food ranking (protein density + fiber bonus).
def co2_food_heuristic_score(food: dict) -> float:
    calories = max(float(food.get("calories", 0)), 1.0)
    protein = float(food.get("protein", 0))
    fiber = float(food.get("fiber", 0))
    return round((protein * 3 + fiber * 1.5) / calories, 4)


# CO3 in app flow: CSP-style meal bundle constraints (limits + repetition control).
def co3_validate_meal_bundle(items: list[tuple[int, float]]) -> tuple[bool, str | None]:
    if len(items) > 8:
        return False, "Please keep one meal within 8 items for cleaner planning."

    counts: dict[int, int] = {}
    for food_id, quantity in items:
        counts[food_id] = counts.get(food_id, 0) + 1
        if counts[food_id] > 2:
            return False, "Same food item repeated too many times in one meal."
        if quantity > 1000:
            return False, "Please enter realistic quantity (max 1000g per item)."

    return True, None


# CO4 in app flow: utility-style daily action policy.
def co4_pick_daily_policy(totals: dict[str, float], targets: dict[str, float], water_glasses: int) -> str:
    calorie_gap = float(targets.get("daily_calories", 0)) - float(totals.get("calories", 0))
    protein_gap = float(targets.get("daily_protein", 0)) - float(totals.get("protein", 0))

    utilities = {
        "IncreaseBalancedMeal": (1 if calorie_gap > 250 else 0) + (1 if protein_gap > 15 else 0),
        "MaintainCurrentPlan": 2 - abs(calorie_gap) / 1200,
        "HydrateAndLightDinner": 1.5 + (1 if water_glasses < 6 else 0),
    }
    return max(utilities, key=utilities.get)


# CO5 in app flow: BN-style dehydration risk from hydration/sugar context.
def co5_estimate_dehydration_risk(water_glasses: int, sugar_total: float, hot_weather: bool = False) -> float:
    bn = {
        "LowWaterIntake": {
            "parents": [],
            "cpt": {(): 0.5 if water_glasses < 6 else 0.15},
        },
        "HotWeather": {
            "parents": [],
            "cpt": {(): 0.7 if hot_weather else 0.35},
        },
        "Dehydrated": {
            "parents": ["LowWaterIntake", "HotWeather"],
            "cpt": {
                (False, False): 0.05,
                (False, True): 0.22,
                (True, False): 0.5,
                (True, True): 0.8,
            },
        },
        "Headache": {
            "parents": ["Dehydrated"],
            "cpt": {
                (False,): 0.15,
                (True,): 0.68,
            },
        },
    }
    evidence = {"Headache": sugar_total > 65}
    return round(_enumeration_ask("Dehydrated", evidence, bn), 4)


# CO2 in history: efficiency score from meal diversity and category spread.
def co2_history_efficiency_score(records: list[dict]) -> float:
    if not records:
        return 0.0

    unique_foods = len({row.get("food_name") for row in records})
    unique_meal_types = len({row.get("meal_type") for row in records})
    total_records = len(records)

    diversity_ratio = min(unique_foods / max(total_records, 1), 1.0)
    meal_coverage = min(unique_meal_types / 4.0, 1.0)
    score = (0.7 * diversity_ratio + 0.3 * meal_coverage) * 100
    return round(score, 1)


# CO3 in history: constraint quality score from quantity and sugar checks.
def co3_history_constraint_quality(records: list[dict]) -> dict[str, float]:
    if not records:
        return {"quality_score": 0.0, "realistic_qty_rate": 0.0, "sugar_safe_rate": 0.0}

    realistic_qty = sum(1 for row in records if 10 <= float(row.get("quantity", 0)) <= 1000)
    sugar_safe = sum(1 for row in records if float(row.get("sugar", 0)) <= 25)

    realistic_qty_rate = realistic_qty / len(records)
    sugar_safe_rate = sugar_safe / len(records)
    quality_score = (0.6 * realistic_qty_rate + 0.4 * sugar_safe_rate) * 100

    return {
        "quality_score": round(quality_score, 1),
        "realistic_qty_rate": round(realistic_qty_rate * 100, 1),
        "sugar_safe_rate": round(sugar_safe_rate * 100, 1),
    }


def generate_co_showcase() -> dict:
    return {
        "CO1": co1_problem_formulation(),
        "CO2": co2_search_comparison(),
        "CO3": co3_csp_schedule(),
        "CO4": co4_decision_agents(),
        "CO5": co5_uncertainty_models(),
    }
