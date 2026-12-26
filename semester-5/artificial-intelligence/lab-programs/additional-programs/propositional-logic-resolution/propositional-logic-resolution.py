# Propositional Logic - Resolution (proof by refutation)
#
# To prove that KB entails a query:
#   1. Convert every KB sentence to CNF clauses
#   2. Negate the query and add its clauses
#   3. Resolve pairs of clauses until the empty clause {} is derived
#   4. If {} is derived the query is entailed. If no new clause can be
#      produced, the query is not entailed.
#
# Syntax:  ~ not   & and   | or   => implies   <=> iff

import re
from itertools import combinations


# ======================= Parsing =======================

def tokenize(text):
    tokens = re.findall(r"<=>|=>|[A-Za-z]\w*|[~&|()]", text)
    if "".join(tokens) != re.sub(r"\s+", "", text):
        raise ValueError(f"Invalid sentence: {text}")
    return tokens


# Operators from lowest to highest precedence
LEVELS = ["<=>", "=>", "|", "&"]


def parse(text):
    tokens = tokenize(text)

    def binary(level):
        if level == len(LEVELS):
            return unary()
        op = LEVELS[level]
        left = binary(level + 1)
        if op == "=>":                       # right associative
            if tokens and tokens[0] == op:
                tokens.pop(0)
                return (op, left, binary(level))
            return left
        while tokens and tokens[0] == op:    # left associative
            tokens.pop(0)
            left = (op, left, binary(level + 1))
        return left

    def unary():
        if not tokens:
            raise ValueError(f"Incomplete sentence: {text}")
        tok = tokens.pop(0)
        if tok == "~":
            return ("~", unary())
        if tok == "(":
            f = binary(0)
            if not tokens or tokens.pop(0) != ")":
                raise ValueError(f"Missing ')' in: {text}")
            return f
        if not tok[0].isalpha():
            raise ValueError(f"Unexpected '{tok}' in: {text}")
        return tok

    formula = binary(0)
    if tokens:
        raise ValueError(f"Unexpected '{tokens[0]}' in: {text}")
    return formula


# ======================= CNF conversion =======================

def cnf(f, positive=True):
    """Set of clauses for f (or for ~f when positive is False).
    A clause is a frozenset of literals such as 'P' or '~P'."""
    if isinstance(f, str):
        return {frozenset([f if positive else "~" + f])}

    op = f[0]
    if op == "~":
        return cnf(f[1], not positive)
    if op == "=>":                           # a => b   is   ~a | b
        return cnf(("|", ("~", f[1]), f[2]), positive)
    if op == "<=>":                          # both directions
        return cnf(("&", ("=>", f[1], f[2]), ("=>", f[2], f[1])), positive)

    left, right = cnf(f[1], positive), cnf(f[2], positive)
    if (op == "&") == positive:              # conjunction: keep all clauses
        clauses = left | right
    else:                                    # disjunction: distribute | over &
        clauses = {a | b for a in left for b in right}
    return {c for c in clauses if not is_tautology(c)}


def negate(literal):
    return literal[1:] if literal[0] == "~" else "~" + literal


def is_tautology(clause):
    return any(negate(literal) in clause for literal in clause)


def ordered(clauses):
    return sorted(clauses, key=lambda c: (len(c), show(c)))


def show(clause):
    if not clause:
        return "{}"
    literals = sorted(clause, key=lambda l: (l.lstrip("~"), l))
    return " | ".join(literals)


# ======================= Resolution =======================

def resolve(c1, c2):
    """All non-trivial resolvents of two clauses."""
    for literal in sorted(c1):
        if negate(literal) in c2:
            resolvent = (c1 - {literal}) | (c2 - {negate(literal)})
            if not is_tautology(resolvent):
                yield resolvent


def resolution(clauses):
    """Return (True, parents) if {} can be derived, else (False, parents)."""
    known = ordered(clauses)
    parents = {c: None for c in known}
    if frozenset() in parents:
        return True, parents

    while True:
        new = []
        for c1, c2 in combinations(known, 2):
            for resolvent in resolve(c1, c2):
                if resolvent not in parents:
                    parents[resolvent] = (c1, c2)
                    new.append(resolvent)
                    if not resolvent:
                        return True, parents
        if not new:
            return False, parents
        known += new


def proof_steps(parents):
    """Only the steps that lead to the empty clause, in order."""
    steps = []

    def visit(clause):
        if parents[clause] is None or clause in steps:
            return
        for parent in parents[clause]:
            visit(parent)
        steps.append(clause)

    visit(frozenset())
    return steps


def entails(kb, query):
    kb_clauses = set()
    for sentence in kb:
        kb_clauses |= cnf(parse(sentence))
    negated = cnf(parse(query), positive=False)

    print("Negated query clauses:", ", ".join(map(show, ordered(negated))) or "none")
    proved, parents = resolution(kb_clauses | negated)

    if proved:
        print("Resolution steps:")
        for i, clause in enumerate(proof_steps(parents), start=1):
            c1, c2 = parents[clause]
            print(f"  {i}. ({show(c1)}) , ({show(c2)})  =>  {show(clause)}")
        print("Empty clause derived.")
    else:
        print("No new clauses can be derived and {} was not found.")
    return proved


# ======================= Main program =======================

KB = ["Q => P", "P => ~Q", "Q | R"]
QUERIES = ["R", "R => P", "Q => R"]


def main():
    print("=" * 48)
    print(" PROPOSITIONAL LOGIC - RESOLUTION")
    print("=" * 48)

    print("\nKnowledge Base and its CNF clauses:")
    for sentence in KB:
        clauses = ", ".join(map(show, ordered(cnf(parse(sentence)))))
        print(f"  {sentence:<10} :  {clauses}")

    for query in QUERIES:
        print(f"\n--- Query: {query} ---")
        result = entails(KB, query)
        print("Result: KB", "ENTAILS" if result else "DOES NOT ENTAIL", query)


if __name__ == "__main__":
    main()
