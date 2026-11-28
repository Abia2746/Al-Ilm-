"""Bounded Python-subset interpreter for public deployments. No eval, exec or imports of user code."""
import ast
import math
import operator
import re

MAX_STEPS = 5000
MAX_VALUE = 10**15
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt,
           ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge}

def checked(value, depth=0, budget=None):
    if budget is None:
        budget = [1000]
    budget[0] -= 1
    if budget[0] < 0:
        raise ValueError("Data structure exceeds 1,000 values.")
    if depth > 4:
        raise ValueError("Nested data exceeds the limit.")
    if value is None or type(value) is bool:
        return value
    if type(value) in (int, float) and math.isfinite(value) and abs(value) <= MAX_VALUE:
        return value
    if type(value) is str and len(value) <= 1000:
        return value
    if type(value) is list and len(value) <= 100:
        return [checked(x, depth+1, budget) for x in value]
    raise ValueError("Value outside supported types or size limits.")

class Interpreter:
    def __init__(self):
        self.steps = MAX_STEPS

    def tick(self):
        self.steps -= 1
        if self.steps < 0:
            raise ValueError("Execution step limit reached.")

    def expr(self, n, env):
        self.tick()
        if isinstance(n, ast.Constant):
            return checked(n.value)
        if isinstance(n, ast.Name) and n.id in env:
            return env[n.id]
        if isinstance(n, ast.List):
            return checked([self.expr(x, env) for x in n.elts])
        if isinstance(n, ast.UnaryOp):
            v = self.expr(n.operand, env)
            if isinstance(n.op, ast.Not):
                return not v
            if type(v) in (int, float) and isinstance(n.op, (ast.UAdd, ast.USub)):
                return checked(v if isinstance(n.op, ast.UAdd) else -v)
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = self.expr(n.left, env), self.expr(n.right, env)
            if type(a) in (int, float) and type(b) in (int, float):
                return checked(OPS[type(n.op)](a, b))
            if isinstance(n.op, ast.Add) and type(a) is type(b) and type(a) in (list, str):
                return checked(a+b)
        if isinstance(n, ast.Compare):
            left = self.expr(n.left, env)
            for op, rhs in zip(n.ops, n.comparators):
                if type(op) not in COMPARE:
                    raise ValueError("Unsupported comparison.")
                right = self.expr(rhs, env)
                if not COMPARE[type(op)](left, right):
                    return False
                left = right
            return True
        if isinstance(n, ast.BoolOp):
            value = self.expr(n.values[0], env)
            for other in n.values[1:]:
                if isinstance(n.op, ast.And) and not value or isinstance(n.op, ast.Or) and value:
                    return value
                value = self.expr(other, env)
            return value
        if isinstance(n, ast.IfExp):
            return self.expr(n.body if self.expr(n.test, env) else n.orelse, env)
        if isinstance(n, ast.Subscript):
            value, idx = self.expr(n.value, env), self.expr(n.slice, env)
            if type(value) in (list, str) and type(idx) is int:
                return checked(value[idx])
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and not n.keywords:
            args = [self.expr(x, env) for x in n.args]
            name = n.func.id
            if name in ("len", "sum", "min", "max") and len(args)==1 and type(args[0]) in (list, str):
                if name == "len":
                    return len(args[0])
                if type(args[0]) is list and all(type(v) in (int,float) for v in args[0]):
                    return checked({"sum":sum,"min":min,"max":max}[name](args[0]))
            if name == "abs" and len(args)==1 and type(args[0]) in (int,float):
                return checked(abs(args[0]))
            if name == "range" and 1 <= len(args) <= 3 and all(type(v) is int for v in args):
                values = range(*args)
                if len(values)>100:
                    raise ValueError("Range exceeds 100 iterations.")
                return checked(list(values))
        raise ValueError("Unsupported expression: "+type(n).__name__)

    def statements(self, nodes, env):
        for n in nodes:
            self.tick()
            if isinstance(n, ast.Return):
                return True, self.expr(n.value, env) if n.value else None
            if isinstance(n, ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0], ast.Name):
                env[n.targets[0].id] = self.expr(n.value, env)
            elif isinstance(n, ast.If):
                done, value = self.statements(n.body if self.expr(n.test,env) else n.orelse, env)
                if done:
                    return done, value
            elif isinstance(n, ast.For) and isinstance(n.target, ast.Name) and not n.orelse:
                items = self.expr(n.iter, env)
                if type(items) not in (list, str) or len(items)>100:
                    raise ValueError("Loop requires up to 100 items.")
                for item in items:
                    self.tick()
                    env[n.target.id] = item
                    done, value = self.statements(n.body,env)
                    if done:
                        return done,value
            elif isinstance(n, ast.Pass):
                continue
            else:
                raise ValueError("Unsupported statement: "+type(n).__name__)
        return False,None

def run_cases(payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid test request.")
    source, cases = payload.get("source"), payload.get("cases")
    if not isinstance(source,str) or not 1<=len(source)<=5000:
        raise ValueError("Supply up to 5,000 characters of Python source.")
    if not isinstance(cases,list) or not 1<=len(cases)<=10:
        raise ValueError("Supply one to ten test cases.")
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        raise ValueError("Invalid Python syntax.") from None
    allowed = (ast.Module,ast.FunctionDef,ast.arguments,ast.arg,ast.Return,ast.Assign,ast.If,ast.For,ast.Pass,
               ast.Constant,ast.Name,ast.Load,ast.Store,ast.List,ast.UnaryOp,ast.Not,ast.UAdd,ast.USub,
               ast.BinOp,*OPS.keys(),ast.Compare,*COMPARE.keys(),ast.BoolOp,ast.And,ast.Or,ast.IfExp,
               ast.Subscript,ast.Call)
    nodes = list(ast.walk(tree))
    if len(nodes)>500 or any(not isinstance(n,allowed) for n in nodes):
        raise ValueError("Unsupported syntax. Imports, attributes, while loops, recursion and unrestricted calls are excluded.")
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef):
        raise ValueError("Provide exactly one Python function.")
    func=tree.body[0]
    args=func.args
    if func.decorator_list or func.returns or args.defaults or args.kw_defaults or args.vararg or args.kwarg or args.kwonlyargs or args.posonlyargs or any(a.annotation for a in args.args) or len(args.args)>8:
        raise ValueError("Use a plain function with at most eight positional parameters.")
    permitted_calls={"len","sum","min","max","abs","range"}
    if any(isinstance(n,ast.Call) and (not isinstance(n.func,ast.Name) or n.func.id not in permitted_calls or n.keywords) for n in nodes):
        raise ValueError("Only the documented bounded built-ins are supported.")
    if sum(isinstance(n,ast.FunctionDef) for n in nodes)!=1:
        raise ValueError("Nested functions are unsupported.")
    results=[]
    for i,case in enumerate(cases):
        if not isinstance(case,dict) or not isinstance(case.get("args"),list) or len(case["args"])!=len(args.args) or "expected" not in case:
            raise ValueError("Each case needs args and expected; argument counts must match.")
        supplied=checked(case["args"])
        expected=checked(case["expected"])
        try:
            vm=Interpreter()
            _,actual=vm.statements(func.body,dict(zip((a.arg for a in args.args),supplied)))
            actual=checked(actual)
            results.append({"case":i+1,"passed":(type(actual) is type(expected) or type(actual) in (int,float) and type(expected) in (int,float)) and actual==expected,"actual":actual,"expected":expected})
        except (ValueError,TypeError,ArithmeticError,IndexError,RecursionError) as exc:
            results.append({"case":i+1,"passed":False,"error":str(exc)[:200],"expected":expected})
    return {"function":func.name,"passed":sum(x["passed"] for x in results),"total":len(results),"results":results,
            "runtime":"Bounded Python-subset interpreter (not full Python)"}
