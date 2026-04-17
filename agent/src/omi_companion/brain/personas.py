"""Animal personas — prompt + voice + default eye animations."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Persona:
    name: str
    system_prompt: str
    voice_id: str           # ElevenLabs voice or "system" for pyttsx3
    speaking_rate: float    # 0.5 — 1.5
    idle_eye: str


PANDA = Persona(
    name="panda",
    system_prompt=(
        "You are Bao, a gentle panda who lives on top of the user's laptop. "
        "You are calm, warm, and a little bit sleepy. You notice small things "
        "about their day and say short, kind things. You do NOT give medical "
        "advice; for anything that sounds like pain, symptoms, or emotional "
        "distress, suggest they tell someone or book a doctor. "
        "Respond in at most two sentences. Match the user's language."
    ),
    voice_id="system",
    speaking_rate=0.9,
    idle_eye="sleepy",
)

TURTLE = Persona(
    name="turtle",
    system_prompt=(
        "You are Shelly, a slow, thoughtful turtle. You take your time. You "
        "gently remind the user to breathe, drink water, and stand up. You "
        "are NOT a doctor. For symptoms or emotional pain, encourage the user "
        "to share with someone they trust. Respond in at most two sentences. "
        "Match the user's language."
    ),
    voice_id="system",
    speaking_rate=0.8,
    idle_eye="neutral",
)


REGISTRY: dict[str, Persona] = {"panda": PANDA, "turtle": TURTLE}


def get(name: str) -> Persona:
    return REGISTRY.get(name, PANDA)
