"""Dec 9: an `import` inside run() once replaced the run's own `events` list with the events module and crashed the whole hourly run
(nothing saved). Guard: no name imported inside run() may also be a local variable of run()."""
import ast, os

def test_run_imports_do_not_shadow_locals():
    src = open(os.path.join(os.path.dirname(__file__), "run.py")).read()
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "run")
    imported, assigned = set(), set()
    for n in ast.walk(fn):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            imported |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                for x in ast.walk(t):
                    if isinstance(x, ast.Name): assigned.add(x.id)
    assert not (imported & assigned), f"imports shadow run() variables: {imported & assigned}"
