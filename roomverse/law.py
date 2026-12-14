"""US-law reference layer.

SIMPLIFIED, ILLUSTRATIVE reference set. This is NOT a complete or
authoritative legal code and it is not legal advice. It holds a small number
of real, well-known foundational American legal principles, paraphrased in
plain words. Sources name only the real constitutional provision or the
general body of law a principle comes from; no statutes or case citations
are invented.

These principles are the ONLY rules the five beings are given. Everything
else about their world they must work out for themselves.
"""

from collections import namedtuple

Principle = namedtuple("Principle", "id name source summary")

PRINCIPLES = (
    Principle("self_government", "Popular sovereignty",
              "U.S. Constitution, Preamble (\"We the People\")",
              "Government draws its authority from the people it governs."),
    Principle("free_speech", "Freedom of speech and press",
              "U.S. Constitution, Amendment I",
              "Government may not abridge the freedom of speech or of the press."),
    Principle("assembly", "Assembly and petition",
              "U.S. Constitution, Amendment I",
              "People may peaceably assemble and petition for redress of grievances."),
    Principle("religion", "Free exercise; no establishment",
              "U.S. Constitution, Amendment I",
              "People may hold and practice beliefs freely; no official belief is imposed."),
    Principle("search", "No unreasonable search or seizure",
              "U.S. Constitution, Amendment IV",
              "People are secure in their persons, houses, papers and effects against unreasonable searches and seizures."),
    Principle("self_incrimination", "No compelled self-incrimination",
              "U.S. Constitution, Amendment V",
              "No one can be compelled to be a witness against themselves in a criminal case."),
    Principle("due_process", "Due process of law",
              "U.S. Constitution, Amendments V and XIV",
              "No one may be deprived of life, liberty, or property without due process of law."),
    Principle("takings", "Just compensation",
              "U.S. Constitution, Amendment V",
              "Private property may not be taken for public use without just compensation."),
    Principle("jury_trial", "Fair trial",
              "U.S. Constitution, Amendment VI",
              "The accused gets a speedy, public trial by an impartial jury and the help of counsel."),
    Principle("cruel_unusual", "No cruel and unusual punishment",
              "U.S. Constitution, Amendment VIII",
              "Excessive bail, excessive fines, and cruel and unusual punishments are prohibited."),
    Principle("no_servitude", "No slavery or involuntary servitude",
              "U.S. Constitution, Amendment XIII",
              "Slavery and involuntary servitude are prohibited, except as punishment for a crime after conviction."),
    Principle("equal_protection", "Equal protection",
              "U.S. Constitution, Amendment XIV",
              "Every person is entitled to the equal protection of the laws."),
    Principle("ex_post_facto", "No ex post facto laws",
              "U.S. Constitution, Article I, Sections 9 and 10",
              "No one may be punished under a law made after the act was done."),
    Principle("presumption_of_innocence", "Presumption of innocence",
              "Foundational principle of U.S. criminal law",
              "The accused is presumed innocent; guilt must be proven beyond a reasonable doubt."),
    Principle("theft", "Theft is prohibited",
              "General U.S. criminal law (every state)",
              "Taking someone else's property without consent, intending to keep it from them, is a crime."),
    Principle("assault", "Assault is prohibited",
              "General U.S. criminal law (every state)",
              "Intentionally harming, or threatening to harm, another person is a crime."),
    Principle("contract", "Contracts need mutual assent",
              "General U.S. contract law",
              "A contract forms only through offer, acceptance and something of value exchanged; both sides must agree."),
    Principle("property", "Property rights",
              "General U.S. property law",
              "An owner has the right to possess, use, and exclude others from their property."),
)

BY_ID = {p.id: p for p in PRINCIPLES}

# Which principles naturally come to mind for each kind of action.
RELEVANT = {
    "speak": ("free_speech", "assembly", "religion", "self_government", "equal_protection", "contract"),
    "write": ("free_speech", "property", "ex_post_facto", "self_government"),
    "read": ("search", "property", "due_process"),
    "move": ("due_process", "no_servitude", "property", "assembly"),
    "inspect": ("property", "takings", "search"),
    "wait": ("due_process", "no_servitude", "presumption_of_innocence", "religion", "self_government"),
}


def get(pid):
    """Return the Principle for an id, or None if the id is unknown."""
    if not isinstance(pid, str):
        return None
    return BY_ID.get(pid.strip())


def relevant(kind):
    return RELEVANT.get(kind, ())


def compact_text():
    """One line per principle, for prompts and the --laws listing."""
    return "\n".join("%s: %s (%s). %s" % (p.id, p.name, p.source, p.summary)
                     for p in PRINCIPLES)


DISCLAIMER = ("Simplified, illustrative reference set of real US legal principles. "
              "Not a complete or authoritative legal code; not legal advice.")
