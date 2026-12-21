"""Solver interface."""

from pyomo.environ import SolverFactory


def solve_model(model, solver='gurobi', time_limit=300, mip_gap=0.01):
    """
    Solve the optimization model.

    Args:
        model: Pyomo model
        solver: Solver name ('gurobi', 'cplex', 'glpk')
        time_limit: Max solve time in seconds
        mip_gap: Optimality gap tolerance

    Returns:
        Solver results object
    """
    solver_obj = SolverFactory(solver)

    # Set solver options
    if solver == 'gurobi':
        solver_obj.options['TimeLimit'] = time_limit
        solver_obj.options['MIPGap'] = mip_gap
    elif solver == 'cplex':
        solver_obj.options['timelimit'] = time_limit
        solver_obj.options['mipgap'] = mip_gap
    elif solver == 'glpk':
        solver_obj.options['tmlim'] = time_limit

    print(f"\nSolving with {solver}...")
    results = solver_obj.solve(model, tee=True)

    return results
