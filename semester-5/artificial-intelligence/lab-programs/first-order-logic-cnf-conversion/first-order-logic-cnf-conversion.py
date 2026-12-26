# First Order Logic - Conversion to Conjunctive Normal Form (CNF)
#
# Steps:
#   1. Eliminate  <=>  and  =>
#   2. Move  ~  inwards
#   3. Standardize variables (a different name for every quantifier)
#   4. Skolemize (remove  exists)
#   5. Drop  forall
#   6. Distribute  |  over  &
#
# Syntax:  ~ not   & and   | or   => implies   <=> iff
#          forall x (...)   exists x (...)
# Names starting with lowercase are variables, uppercase are constants.
# Example: forall x (Food(x) => Likes(John, x))

import re


# ======================= Parsing =======================

TOKEN = r"<=>|=>|[A-Za-z_]\w*|[~&|(),]"

# Operators from lowest to highest precedence
LEVELS = ["<=>", "=>", "|", "&"]


def parse(text):
    tokens = re.findall(TOKEN, text)
    if "".join(tokens) != re.sub(r"\s+", "", text):
        raise ValueError("unexpected character in the statement")

    def peek():
        return tokens[0] if tokens else None

    def take(expected=None):
        if not tokens:
            raise ValueError("the statement is incomplete")
        tok = tokens.pop(0)
        if expected and tok != expected:
            raise ValueError(f"expected '{expected}' but found '{tok}'")
        return tok

    def name():
        tok = take()
        if not re.match(r"[A-Za-z_]", tok) or tok in ("forall", "exists"):
            raise ValueError(f"expected a name but found '{tok}'")
        return tok

    def binary(level):
        if level == len(LEVELS):
            return unary()
        op = LEVELS[level]
        left = binary(level + 1)
        if op == "=>":                       # right associative
            if peek() == op:
                take()
                return (op, left, binary(level))
            return left
        while peek() == op:                  # left associative
            take()
            left = (op, left, binary(level + 1))
        return left

    def unary():
        if peek() == "~":
            take()
            return ("~", unary())
        if peek() in ("forall", "exists"):
            quantifier, var = take(), name()
            if not is_var(var):
                raise ValueError(f"variable '{var}' must start with lowercase")
            return (quantifier, var, unary())
        if peek() == "(":
            take()
            f = binary(0)
            take(")")
            return f
        return ("pred", name(), arguments())

    def arguments():
        args = []
        if peek() == "(":
            take()
            args.append(term())
            while peek() == ",":
                take()
                args.append(term())
            take(")")
        return tuple(args)

    def term():
        symbol = name()
        return ("fn", symbol, arguments()) if peek() == "(" else symbol

    formula = binary(0)
    if tokens:
        raise ValueError(f"unexpected '{tokens[0]}'")
    return formula


def is_var(t):
    return isinstance(t, str) and not t[0].isupper()


# ======================= Conversion steps =======================

def eliminate_implications(f):
    op = f[0]
    if op == "pred":
        return f
    if op == "~":
        return ("~", eliminate_implications(f[1]))
    if op in ("forall", "exists"):
        return (op, f[1], eliminate_implications(f[2]))
    a, b = eliminate_implications(f[1]), eliminate_implications(f[2])
    if op == "=>":
        return ("|", ("~", a), b)
    if op == "<=>":
        return ("&", ("|", ("~", a), b), ("|", ("~", b), a))
    return (op, a, b)


OPPOSITE = {"&": "|", "|": "&", "forall": "exists", "exists": "forall"}


def move_not_inwards(f, negated=False):
    op = f[0]
    if op == "pred":
        return ("~", f) if negated else f
    if op == "~":
        return move_not_inwards(f[1], not negated)
    new_op = OPPOSITE[op] if negated else op
    if op in ("forall", "exists"):
        return (new_op, f[1], move_not_inwards(f[2], negated))
    return (new_op, move_not_inwards(f[1], negated), move_not_inwards(f[2], negated))


def substitute(t, env):
    """Replace variables inside a term."""
    if isinstance(t, tuple):
        return ("fn", t[1], tuple(substitute(a, env) for a in t[2]))
    return env.get(t, t)


def all_names(f):
    """Every name used in a formula, so that new names never clash."""
    if isinstance(f, str):
        return {f}
    return set().union(*(all_names(part) for part in f)) if f else set()


def standardize_variables(f):
    used = all_names(f)
    seen = set()

    def fresh(var):
        candidate, i = var, 1
        while candidate in seen or (i > 1 and candidate in used):
            candidate, i = f"{var}{i}", i + 1
        seen.add(candidate)
        return candidate

    def walk(f, env):
        op = f[0]
        if op == "pred":
            return ("pred", f[1], tuple(substitute(a, env) for a in f[2]))
        if op == "~":
            return ("~", walk(f[1], env))
        if op in ("forall", "exists"):
            var = fresh(f[1])
            return (op, var, walk(f[2], {**env, f[1]: var}))
        return (op, walk(f[1], env), walk(f[2], env))

    seen |= free_variables(f)
    return walk(f, {})


def free_variables(f, bound=frozenset()):
    if isinstance(f, str):
        return {f} if is_var(f) and f not in bound else set()
    op = f[0]
    if op in ("pred", "fn"):
        return set().union(*(free_variables(a, bound) for a in f[2]))
    if op in ("forall", "exists"):
        return free_variables(f[2], bound | {f[1]})
    return set().union(*(free_variables(a, bound) for a in f[1:]))


def skolemize(f):
    """Returns the formula without 'exists' and the replacements made."""
    used = all_names(f)
    replaced = []

    def new_symbol(letter):
        i = 1
        while f"{letter}{i}" in used:
            i += 1
        used.add(f"{letter}{i}")
        return f"{letter}{i}"

    def walk(f, universals, env):
        op = f[0]
        if op == "pred":
            return ("pred", f[1], tuple(substitute(a, env) for a in f[2]))
        if op == "~":
            return ("~", walk(f[1], universals, env))
        if op == "forall":
            return (op, f[1], walk(f[2], universals + (f[1],), env))
        if op == "exists":
            if universals:       # depends on the enclosing forall variables
                skolem = ("fn", new_symbol("F"), universals)
            else:
                skolem = new_symbol("C")
            replaced.append((f[1], skolem))
            return walk(f[2], universals, {**env, f[1]: skolem})
        return (op, walk(f[1], universals, env), walk(f[2], universals, env))

    # free variables are treated as universally quantified
    return walk(f, tuple(sorted(free_variables(f))), {}), replaced


def drop_universals(f):
    if f[0] == "forall":
        return drop_universals(f[2])
    if f[0] in ("&", "|"):
        return (f[0], drop_universals(f[1]), drop_universals(f[2]))
    return f


def distribute(f):
    if f[0] not in ("&", "|"):
        return f
    a, b = distribute(f[1]), distribute(f[2])
    if f[0] == "|":
        if a[0] == "&":
            return ("&", distribute(("|", a[1], b)), distribute(("|", a[2], b)))
        if b[0] == "&":
            return ("&", distribute(("|", a, b[1])), distribute(("|", a, b[2])))
    return (f[0], a, b)


def flatten(f, op):
    """Operands of a chain of the same operator, without repetitions."""
    if f[0] != op:
        return [f]
    parts = flatten(f[1], op) + flatten(f[2], op)
    return list(dict.fromkeys(parts))


def to_clauses(f):
    """List of clauses; clauses that are always true are left out."""
    clauses = []
    for part in flatten(f, "&"):
        clause = flatten(part, "|")
        if any(("~", literal) in clause for literal in clause):
            continue
        if set(clause) not in [set(c) for c in clauses]:
            clauses.append(clause)
    return clauses


# ======================= Printing =======================

SYMBOL = {"&": "∧", "|": "∨", "=>": "⇒", "<=>": "⇔", "forall": "∀", "exists": "∃"}


def show_term(t):
    if isinstance(t, tuple):
        return f"{t[1]}({', '.join(map(show_term, t[2]))})"
    return t


def show(f, outer=None):
    op = f[0]
    if op == "pred":
        return f[1] + (f"({', '.join(map(show_term, f[2]))})" if f[2] else "")
    if op == "~":
        return "¬" + show(f[1], "~")
    if op in ("forall", "exists"):
        return f"{SYMBOL[op]}{f[1]} {show(f[2], op)}"
    text = f"{show(f[1], op)} {SYMBOL[op]} {show(f[2], op)}"
    if outer is None or (outer == op and op in ("&", "|")):
        return text
    return f"({text})"


# ======================= Main program =======================

DEFAULT = "forall x (forall y (Animal(y) => Loves(x, y)) => exists y Loves(y, x))"


def convert(statement):
    f = parse(statement)
    print("\nGiven statement:\n  ", show(f))

    f = eliminate_implications(f)
    print("\nStep 1: Eliminate ⇔ and ⇒\n  ", show(f))

    f = move_not_inwards(f)
    print("\nStep 2: Move ¬ inwards\n  ", show(f))

    f = standardize_variables(f)
    print("\nStep 3: Standardize variables\n  ", show(f))

    f, replaced = skolemize(f)
    print("\nStep 4: Skolemize\n  ", show(f))
    for var, skolem in replaced:
        print(f"   [{var} replaced by {show_term(skolem)}]")

    f = drop_universals(f)
    print("\nStep 5: Drop ∀\n  ", show(f))

    f = distribute(f)
    print("\nStep 6: Distribute ∨ over ∧\n  ", show(f))

    clauses = to_clauses(f)
    print("\nCNF clauses:")
    for i, clause in enumerate(clauses, start=1):
        print(f"  {i}. " + " ∨ ".join(map(show, clause)))
    if not clauses:
        print("  None: the statement is always true.")
    return clauses


def main():
    print("=" * 60)
    print(" FIRST ORDER LOGIC - CONVERSION TO CNF")
    print("=" * 60)
    print("Use: ~  &  |  =>  <=>  forall x (...)  exists x (...)")
    print("Enter a statement (press Enter for the example):")
    statement = input("> ").strip() or DEFAULT
    try:
        convert(statement)
    except ValueError as error:
        print("Invalid statement:", error)


if __name__ == "__main__":
    main()
