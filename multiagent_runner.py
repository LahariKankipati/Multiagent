import argparse
import json
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Tuple, Optional

import requests

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "mistral:7b-instruct"


def now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


def write_jsonl(path: str, record: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


# =============================
# UI / Interactive helpers
# =============================
ARCH_CHOICES = ["no_interaction", "hypermerge", "all_to_all", "star"]
PROTOCOL_CHOICES = ["no_comm", "turn_taking", "solo_sync", "random", "blackboard", "parallel_then_merge"]

COMPAT = {
    "no_interaction": {"no_comm"},
    "hypermerge": set(PROTOCOL_CHOICES),  # ignored
    "all_to_all": set(PROTOCOL_CHOICES),
    "star": {"no_comm", "turn_taking", "solo_sync", "blackboard", "parallel_then_merge"},
}

ARCH_MENU = {
    "1": "no_interaction",
    "2": "hypermerge",
    "3": "all_to_all",
    "4": "star",
}

PROTOCOL_MENU = {
    "1": "no_comm",
    "2": "turn_taking",
    "3": "solo_sync",
    "4": "random",
    "5": "blackboard",
    "6": "parallel_then_merge",
}


def print_capabilities(script_name: str = "multiagent_runner.py") -> None:
    print("\n================= CAPABILITIES =================")
    print("Architectures (choose one):")
    print("  1) no_interaction   : AgentA and AgentB work independently (ONLY protocol=no_comm)")
    print("  2) hypermerge       : AgentA and AgentB work independently, then HyperAgent merges (protocol ignored)")
    print("  3) all_to_all       : Both agents share information depending on protocol")
    print("  4) star             : Star-shaped (hub/spoke). Hub=AgentB, Spoke=AgentA")

    print("\nProtocols (choose one):")
    print("  1) no_comm             : no communication (independent answers)")
    print("  2) turn_taking         : A then B then A then B (sequential back-and-forth)")
    print("  3) solo_sync           : solo ideation + periodic sync (every sync_every rounds)")
    print("  4) random              : random communication (steps, p_share, seed)")
    print("  5) blackboard          : async read/write via shared blackboard")
    print("  6) parallel_then_merge : both A and B respond together, share, then both respond again with combined input")

    print("\nExamples (manual CLI, optional):")
    print(f"  python {script_name} --arch all_to_all --protocol turn_taking --rounds 2")
    print(f"  python {script_name} --arch star --protocol blackboard --rounds 2")
    print("=================================================\n")


def ask_choice(prompt: str, mapping: Dict[str, str]) -> str:
    while True:
        ans = input(prompt).strip().lower()
        if ans in mapping:
            return mapping[ans]
        print(f"Invalid input. Choose one of: {', '.join(mapping.keys())}")


def ask_int(prompt: str, default: int, min_v: int = 1, max_v: int = 9999) -> int:
    while True:
        raw = input(f"{prompt} [{default}]: ").strip()
        if not raw:
            return default
        if raw.isdigit():
            v = int(raw)
            if min_v <= v <= max_v:
                return v
        print(f"Enter an integer between {min_v} and {max_v}.")


def ask_float(prompt: str, default: float, min_v: float = 0.0, max_v: float = 1.0) -> float:
    while True:
        raw = input(f"{prompt} [{default}]: ").strip()
        if not raw:
            return default
        try:
            v = float(raw)
            if min_v <= v <= max_v:
                return v
        except ValueError:
            pass
        print(f"Enter a number between {min_v} and {max_v}.")


def interactive_config() -> Dict[str, object]:
    print_capabilities()

    arch = ask_choice("Select architecture (1/2/3/4): ", ARCH_MENU)

    if arch == "hypermerge":
        # protocol ignored, but we still ask for clarity
        protocol = "turn_taking"
        print("Note: hypermerge ignores protocol (it always does A, B, then HyperAgent merges).")
    else:
        # show only compatible protocols
        allowed = COMPAT[arch]
        print(f"\nAllowed protocols for {arch}: {', '.join(sorted(allowed))}")
        print("Protocol options:")
        print("  1) no_comm             : no communication (independent answers)")
        print("  2) turn_taking         : A then B then A then B (sequential)")
        print("  3) solo_sync           : solo ideation + periodic sync")
        print("  4) random              : random communication")
        print("  5) blackboard          : async read/write via shared blackboard")
        print("  6) parallel_then_merge : both start together, share, then both respond with combined input")
        while True:
            protocol = ask_choice("Select protocol (1/2/3/4/5/6): ", PROTOCOL_MENU)
            if protocol in allowed:
                print(f"✓ Selected protocol: {protocol}")
                break
            print(f"✗ Protocol '{protocol}' is not allowed for arch '{arch}'. Try again.")

    rounds = 2
    sync_every = 2
    steps = 6
    p_share = 0.6
    seed = 7

    # ask only what’s needed
    if arch in {"all_to_all", "star"} and protocol in {"turn_taking", "solo_sync", "blackboard", "parallel_then_merge"}:
        rounds = ask_int("Rounds", default=2, min_v=1, max_v=20)

    if protocol == "solo_sync":
        sync_every = ask_int("Sync every N rounds", default=2, min_v=1, max_v=20)

    if protocol == "random":
        steps = ask_int("Random steps", default=6, min_v=1, max_v=50)
        p_share = ask_float("Probability of sharing to shared channel (p_share)", default=0.6, min_v=0.0, max_v=1.0)
        seed = ask_int("Random seed", default=7, min_v=0, max_v=10_000)

    # Ask for finalizer choice (except for hypermerge which always uses HyperAgent)
    if arch == "hypermerge":
        use_hyperagent = True
        print("\nNote: hypermerge architecture always uses HyperAgent for merging.")
    else:
        FINALIZER_MENU = {
            "1": "finalizer",
            "2": "hyperagent",
        }
        print("\n" + "="*50)
        print("Final Answer Generation Method:")
        print("="*50)
        print("  1) AgentB Last Response : Uses AgentB's last response as final answer")
        print("  2) HyperAgent            : Merges and integrates all responses")
        finalizer_choice = ask_choice("Select final answer method (1/2): ", FINALIZER_MENU)
        use_hyperagent = (finalizer_choice == "hyperagent")
        if use_hyperagent:
            print("✓ Using HyperAgent for final answer")
        else:
            print("✓ Using AgentB's last response as final answer")

    return {
        "arch": arch,
        "protocol": protocol,
        "rounds": rounds,
        "sync_every": sync_every,
        "steps": steps,
        "p_share": p_share,
        "seed": seed,
        "use_hyperagent": use_hyperagent,
    }


def read_task_multiline() -> str:
    print("\nEnter your task prompt. Type END on a new line to finish:")
    lines = []
    while True:
        line = input()
        if line.strip() == "END":
            break
        lines.append(line)
    return "\n".join(lines).strip()


# =============================
# Core LLM + Agents
# =============================
@dataclass
class OllamaClient:
    model: str = DEFAULT_MODEL
    num_ctx: int = 4096
    num_predict: int = 700
    temperature: float = 0.6
    top_p: float = 0.9
    timeout: int = 300

    def chat(self, messages: List[Dict[str, str]]) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
                "temperature": self.temperature,
                "top_p": self.top_p,
            },
        }
        r = requests.post(OLLAMA_CHAT_URL, json=payload, timeout=self.timeout)
        r.raise_for_status()
        return r.json()["message"]["content"]


@dataclass
class Agent:
    name: str
    system_prompt: str
    client: OllamaClient
    private_history: List[Tuple[str, str]] = field(default_factory=list)

    def reset(self) -> None:
        self.private_history = []

    def respond(self, task: str, extra_context: str = "", remember_private: bool = True) -> str:
        user_msg = task if not extra_context else f"{extra_context}\n\nTASK:\n{task}"
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_msg},
        ]
        out = self.client.chat(messages)
        if remember_private:
            self.private_history.append(("task", task))
            self.private_history.append(("out", out))
        return out


def get_agentb_last_response(transcript: List[Tuple[str, str]]) -> str:
    """Get the last response from AgentB in the transcript."""
    # Find the last response from AgentB
    for who, text in reversed(transcript):
        if who == "AgentB":
            return text
    # If no AgentB response found, return empty string
    return ""


def finalize_from_transcript(finalizer: Agent, task: str, transcript: List[Tuple[str, str]], run_meta: str) -> str:
    convo = "\n\n".join([f"{who}:\n{text}" for who, text in transcript])

    final_prompt = (
        "You are the Finalizer.\n"
        "Use ONLY the transcript below to produce the BEST final answer to the TASK.\n\n"
        "Context (do NOT mention this in the final output):\n"
        f"{run_meta}\n\n"
        "Rules:\n"
        "- Do NOT repeat the transcript.\n"
        "- Do NOT introduce brand new ideas unless already present in the transcript.\n"
        "- Follow the requested format strictly.\n"
        "- Output ONLY the final deliverable.\n\n"
        f"TASK:\n{task}\n\n"
        f"TRANSCRIPT:\n{convo}\n\n"
        "FINAL ANSWER:"
    )
    return finalizer.respond(final_prompt, extra_context="", remember_private=False)


def merge_with_hyperagent(hyper: Agent, task: str, transcript: List[Tuple[str, str]], run_meta: str) -> str:
    """Analyze and merge transcript using HyperAgent - compares responses to task and provides best answer."""
    # Separate AgentA and AgentB responses
    agent_a_responses = [text for who, text in transcript if who == "AgentA"]
    agent_b_responses = [text for who, text in transcript if who == "AgentB"]
    
    agent_a_combined = "\n\n".join([f"Response {i+1}:\n{resp}" for i, resp in enumerate(agent_a_responses)])
    agent_b_combined = "\n\n".join([f"Response {i+1}:\n{resp}" for i, resp in enumerate(agent_b_responses)])
    
    merge_prompt = (
        "You are a HyperAgent - an advanced AI analyzer and integrator.\n"
        "Your task is to ANALYZE both agents' responses, COMPARE them against the original task requirements, "
        "and provide the BEST possible answer that addresses the task.\n\n"
        "Context (do NOT mention this in the final output):\n"
        f"{run_meta}\n\n"
        "INSTRUCTIONS:\n"
        "1. CAREFULLY READ the original TASK below - understand what is being asked.\n"
        "2. ANALYZE AgentA's responses - identify strengths, key ideas, and how well they address the task.\n"
        "3. ANALYZE AgentB's responses - identify strengths, key ideas, and how well they address the task.\n"
        "4. COMPARE both responses against the task requirements:\n"
        "   - Which response better addresses the task?\n"
        "   - What unique insights does each agent provide?\n"
        "   - Are there gaps or missing elements in either response?\n"
        "5. SYNTHESIZE the best answer by:\n"
        "   - Combining the strongest elements from both responses\n"
        "   - Ensuring all task requirements are addressed\n"
        "   - Removing duplicates and resolving conflicts\n"
        "   - Filling any gaps to provide a complete answer\n"
        "   - Following the exact format requested in the task\n\n"
        "CRITICAL RULES:\n"
        "- Your answer must DIRECTLY and EXACTLY address the original task requirements.\n"
        "- If the task specifies a NUMBER (e.g., 'top 3', '5 features', '2 options'), you MUST provide EXACTLY that number - no more, no less.\n"
        "- If the task asks for 'top 3 features', provide EXACTLY 3 features, not 4, 5, or 6.\n"
        "- If the task asks for a specific format, follow it EXACTLY.\n"
        "- Prioritize task compliance over including all ideas from both agents.\n"
        "- If one agent's response is clearly superior, use it as the foundation but enhance it with insights from the other.\n"
        "- If both responses have valuable elements, intelligently merge them while respecting the task's constraints.\n"
        "- Do NOT simply concatenate the responses - create a coherent, unified answer.\n"
        "- Do NOT introduce completely new ideas not present in either response.\n"
        "- Do NOT exceed the number or format specified in the task.\n"
        "- Follow the requested format and structure from the task EXACTLY.\n"
        "- Output ONLY the final answer - no explanations or meta-commentary.\n\n"
        f"ORIGINAL TASK:\n{task}\n\n"
        f"AGENT A RESPONSES:\n{agent_a_combined}\n\n"
        f"AGENT B RESPONSES:\n{agent_b_combined}\n\n"
        "Based on your analysis and comparison, provide the BEST ANSWER that addresses the original task:"
    )
    return hyper.respond(merge_prompt, extra_context="", remember_private=False)


# =============================
# Blackboard + Protocols
# =============================
@dataclass
class Blackboard:
    notes: List[Tuple[str, str]] = field(default_factory=list)

    def write(self, who: str, text: str) -> None:
        self.notes.append((who, text))

    def read(self, last_k: int = 20) -> str:
        tail = self.notes[-last_k:]
        if not tail:
            return ""
        return "BLACKBOARD (latest):\n" + "\n".join([f"- {w}: {t}" for w, t in tail])


def protocol_no_comm(agents: List[Agent], task: str) -> List[Tuple[str, str]]:
    transcript = []
    for a in agents:
        out = a.respond(task, extra_context="", remember_private=True)
        transcript.append((a.name, out))
    return transcript


def protocol_turn_taking_all_to_all(agents: List[Agent], task: str, rounds: int) -> List[Tuple[str, str]]:
    transcript: List[Tuple[str, str]] = []
    shared = "Shared transcript begins.\n"

    for r in range(1, rounds + 1):
        for a in agents:
            out = a.respond(task, extra_context=shared, remember_private=True)
            transcript.append((a.name, out))
            shared += f"\n[{a.name}] (round {r}): {out}\n"
            shared = shared[-8000:]
    return transcript


def protocol_solo_then_periodic_sync(agents: List[Agent], task: str, rounds: int, sync_every: int) -> List[Tuple[str, str]]:
    transcript: List[Tuple[str, str]] = []
    shared_sync = "SYNC BOARD:\n"
    private_ctx: Dict[str, str] = {a.name: "" for a in agents}

    for r in range(1, rounds + 1):
        for a in agents:
            out = a.respond(task, extra_context=private_ctx[a.name], remember_private=True)
            transcript.append((a.name, out))
            private_ctx[a.name] += f"\n[{a.name} private]: {out}\n"
            private_ctx[a.name] = private_ctx[a.name][-4000:]

        if r % sync_every == 0:
            sync_blob = ""
            for a in agents:
                snippet = private_ctx[a.name][-1000:]
                sync_blob += f"\n--- {a.name} (recent) ---\n{snippet}\n"
            shared_sync += f"\n=== SYNC ROUND {r} ===\n{sync_blob}\n"
            shared_sync = shared_sync[-8000:]

            for a in agents:
                private_ctx[a.name] = shared_sync

    return transcript


def protocol_random_comm_all_to_all(agents: List[Agent], task: str, steps: int, p_share: float, seed: int) -> List[Tuple[str, str]]:
    rng = random.Random(seed)
    transcript: List[Tuple[str, str]] = []
    shared = "SHARED CHANNEL:\n"
    private_ctx: Dict[str, str] = {a.name: "" for a in agents}

    for step in range(1, steps + 1):
        a = rng.choice(agents)
        share = rng.random() < p_share
        ctx = shared if share else private_ctx[a.name]

        out = a.respond(task, extra_context=ctx, remember_private=True)
        transcript.append((a.name, out))

        if share:
            shared += f"\n[{a.name}] (step {step}): {out}\n"
            shared = shared[-8000:]
        else:
            private_ctx[a.name] += f"\n[{a.name} private] (step {step}): {out}\n"
            private_ctx[a.name] = private_ctx[a.name][-4000:]

    return transcript


def protocol_blackboard_async(agents: List[Agent], task: str, rounds: int) -> Tuple[List[Tuple[str, str]], Blackboard]:
    bb = Blackboard()
    transcript: List[Tuple[str, str]] = []
    bb.write("SYSTEM", f"Task:\n{task}")

    for r in range(1, rounds + 1):
        for a in agents:
            ctx = bb.read(last_k=20)
            out = a.respond(task, extra_context=ctx, remember_private=True)
            transcript.append((a.name, out))
            bb.write(a.name, out)
    return transcript, bb


def protocol_parallel_then_merge_all_to_all(agents: List[Agent], task: str, rounds: int) -> List[Tuple[str, str]]:
    """
    Both agents start together (each responds independently), then they exchange
    and see each other's response; then both respond again using the combined input.
    Round 1: A and B both respond with no shared context. Then combine A1+B1.
    Round 2: A and B both respond with shared context A1+B1. Then combine into shared.
    And so on.
    """
    transcript: List[Tuple[str, str]] = []
    shared = ""

    for r in range(1, rounds + 1):
        round_outs: List[Tuple[str, str]] = []
        for a in agents:
            out = a.respond(task, extra_context=shared, remember_private=True)
            transcript.append((a.name, out))
            round_outs.append((a.name, out))
        for who, text in round_outs:
            shared += f"\n[{who}] (round {r}):\n{text}\n"
        shared = shared[-8000:]
    return transcript


# =============================
# Architectures
# =============================
def arch_no_interaction(task: str, agentA: Agent, agentB: Agent, finalizer: Agent, hyper: Agent, protocol: str, run_meta: str, use_hyperagent: bool):
    if protocol != "no_comm":
        raise ValueError("No-interaction architecture only supports protocol=no_comm.")
    transcript = protocol_no_comm([agentA, agentB], task)
    if use_hyperagent:
        final = merge_with_hyperagent(hyper, task, transcript, run_meta)
    else:
        final = get_agentb_last_response(transcript)
    return {"transcript": transcript, "final": final}


def arch_no_interaction_hypermerge(task: str, agentA: Agent, agentB: Agent, hyper: Agent):
    a_out = agentA.respond(task)
    b_out = agentB.respond(task)
    merge_prompt = (
        "You are a hyper-agent integrator.\n"
        "Merge the two agents' answers into ONE best final answer.\n"
        "Remove duplicates, resolve conflicts, and produce a clean final output.\n\n"
        f"AgentA:\n{a_out}\n\nAgentB:\n{b_out}"
    )
    final = hyper.respond(merge_prompt, extra_context="", remember_private=False)
    transcript = [("AgentA", a_out), ("AgentB", b_out), ("HyperAgent", final)]
    return {"transcript": transcript, "final": final}


def arch_all_to_all(task: str, agentA: Agent, agentB: Agent, finalizer: Agent, hyper: Agent,
                    protocol: str, rounds: int, sync_every: int, steps: int, p_share: float, seed: int, run_meta: str, use_hyperagent: bool):
    agents = [agentA, agentB]

    if protocol == "no_comm":
        transcript = protocol_no_comm(agents, task)
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)
        return {"transcript": transcript, "final": final}

    if protocol == "turn_taking":
        transcript = protocol_turn_taking_all_to_all(agents, task, rounds=rounds)
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)
        return {"transcript": transcript, "final": final}

    if protocol == "solo_sync":
        transcript = protocol_solo_then_periodic_sync(agents, task, rounds=rounds, sync_every=sync_every)
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)
        return {"transcript": transcript, "final": final}

    if protocol == "random":
        transcript = protocol_random_comm_all_to_all(agents, task, steps=steps, p_share=p_share, seed=seed)
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)
        return {"transcript": transcript, "final": final}

    if protocol == "blackboard":
        transcript, bb = protocol_blackboard_async(agents, task, rounds=rounds)
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)
        return {"transcript": transcript, "blackboard": bb.notes, "final": final}

    if protocol == "parallel_then_merge":
        transcript = protocol_parallel_then_merge_all_to_all(agents, task, rounds=rounds)
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)
        return {"transcript": transcript, "final": final}

    raise ValueError(f"Unknown protocol: {protocol}")


def arch_star(task: str, hub: Agent, spoke: Agent, finalizer: Agent, hyper: Agent,
             protocol: str, rounds: int, sync_every: int, run_meta: str, use_hyperagent: bool):
    transcript: List[Tuple[str, str]] = []
    hub_ctx = "HUB CONTEXT:\n"

    if protocol == "no_comm":
        s_out = spoke.respond(task)
        h_out = hub.respond(task)
        transcript = [(spoke.name, s_out), (hub.name, h_out)]
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)  # hub is AgentB
        return {"transcript": transcript, "final": final}

    if protocol == "turn_taking":
        for r in range(1, rounds + 1):
            s_out = spoke.respond(task, extra_context=hub_ctx)
            transcript.append((spoke.name, s_out))

            hub_prompt = (
                f"{hub_ctx}\n\n"
                f"Spoke message (round {r}) from {spoke.name}:\n{s_out}\n\n"
                "As the HUB, respond with: (1) integrated best direction, (2) next instruction to spoke."
            )
            h_out = hub.respond(hub_prompt, extra_context="", remember_private=True)
            transcript.append((hub.name, h_out))

            hub_ctx += f"\n[Spoke {spoke.name}] (round {r}): {s_out}\n[Hub] (round {r}): {h_out}\n"
            hub_ctx = hub_ctx[-8000:]

        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)  # hub is AgentB
        return {"transcript": transcript, "final": final}

    if protocol == "solo_sync":
        spoke_private = ""
        for r in range(1, rounds + 1):
            s_out = spoke.respond(task, extra_context=spoke_private)
            transcript.append((spoke.name, s_out))
            spoke_private += f"\n[{spoke.name} private] (round {r}): {s_out}\n"
            spoke_private = spoke_private[-4000:]

            if r % sync_every == 0:
                hub_prompt = (
                    f"{hub_ctx}\n\n"
                    f"Periodic SYNC from spoke {spoke.name} (round {r}):\n{spoke_private}\n\n"
                    "As HUB: integrate this into a concise plan + next instruction."
                )
                h_out = hub.respond(hub_prompt, extra_context="", remember_private=True)
                transcript.append((hub.name, h_out))
                hub_ctx += f"\n[SYNC {spoke.name}] (round {r}): {spoke_private}\n[Hub]: {h_out}\n"
                hub_ctx = hub_ctx[-8000:]

        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)  # hub is AgentB
        return {"transcript": transcript, "final": final}

    if protocol == "blackboard":
        bb = Blackboard()
        bb.write("SYSTEM", f"Task:\n{task}")

        for r in range(1, rounds + 1):
            s_out = spoke.respond(task, extra_context=bb.read())
            transcript.append((spoke.name, s_out))
            bb.write(spoke.name, s_out)

            h_out = hub.respond(
                "Read the blackboard and write an integrated direction + next instruction.",
                extra_context=bb.read(),
                remember_private=True
            )
            transcript.append((hub.name, h_out))
            bb.write(hub.name, h_out)

        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)  # hub is AgentB
        return {"transcript": transcript, "blackboard": bb.notes, "final": final}

    if protocol == "parallel_then_merge":
        transcript = protocol_parallel_then_merge_all_to_all([spoke, hub], task, rounds=rounds)
        if use_hyperagent:
            final = merge_with_hyperagent(hyper, task, transcript, run_meta)
        else:
            final = get_agentb_last_response(transcript)  # hub is AgentB
        return {"transcript": transcript, "final": final}

    raise ValueError("Star architecture supports protocols: no_comm, turn_taking, solo_sync, blackboard, parallel_then_merge.")


# =============================
# Runner
# =============================
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--arch", choices=ARCH_CHOICES, default=None)
    parser.add_argument("--protocol", choices=PROTOCOL_CHOICES, default=None)

    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--sync_every", type=int, default=2)
    parser.add_argument("--steps", type=int, default=6)
    parser.add_argument("--p_share", type=float, default=0.6)
    parser.add_argument("--seed", type=int, default=7)

    parser.add_argument("--log", default="runs.jsonl")
    parser.add_argument("--interactive", action="store_true", help="Force interactive selection")
    parser.add_argument("--use_hyperagent", action="store_true", help="Use HyperAgent instead of Finalizer for final answer")
    args = parser.parse_args()

    # If user runs without flags, or forces interactive, ask interactively
    if args.interactive or args.arch is None or args.protocol is None:
        cfg = interactive_config()
        args.arch = cfg["arch"]
        args.protocol = cfg["protocol"]
        args.rounds = cfg["rounds"]
        args.sync_every = cfg["sync_every"]
        args.steps = cfg["steps"]
        args.p_share = cfg["p_share"]
        args.seed = cfg["seed"]
        args.use_hyperagent = cfg["use_hyperagent"]
    else:
        # If not interactive, validate protocol is compatible with architecture
        if args.arch in COMPAT:
            allowed = COMPAT[args.arch]
            if args.protocol not in allowed:
                print(f"✗ Error: Protocol '{args.protocol}' is not compatible with architecture '{args.arch}'")
                print(f"  Allowed protocols for {args.arch}: {', '.join(sorted(allowed))}")
                return
        
        # If not interactive and use_hyperagent not specified, ask user
        if not hasattr(args, 'use_hyperagent') or (not args.use_hyperagent and args.arch != "hypermerge"):
            FINALIZER_MENU = {
                "1": "finalizer",
                "2": "hyperagent",
            }
            print("\n" + "="*50)
            print("Final Answer Generation Method:")
            print("="*50)
            print("  1) AgentB Last Response : Uses AgentB's last response as final answer")
            print("  2) HyperAgent            : Merges and integrates all responses")
            finalizer_choice = ask_choice("Select final answer method (1/2): ", FINALIZER_MENU)
            args.use_hyperagent = (finalizer_choice == "hyperagent")
            if args.use_hyperagent:
                print("✓ Using HyperAgent for final answer")
            else:
                print("✓ Using AgentB's last response as final answer")
        elif args.arch == "hypermerge":
            args.use_hyperagent = True
            print("\nNote: hypermerge architecture always uses HyperAgent for merging.")

    client = OllamaClient(
        model=args.model,
        num_ctx=4096,
        num_predict=384,
        temperature=0.6,
        top_p=0.9
    )

    agentA = Agent(
        name="AgentA",
        system_prompt="You are Agent A (Brainstormer). Generate diverse ideas and solutions. Be creative but feasible.",
        client=client
    )
    agentB = Agent(
        name="AgentB",
        system_prompt="You are Agent B (Brainstormer). Generate diverse ideas and solutions. Be creative but feasible.",
        client=client
    )
    hyper = Agent(
        name="HyperAgent",
        system_prompt="You are a HyperAgent - an advanced AI analyzer and integrator. You analyze multiple agent responses, compare them against the original task requirements, and provide the best answer that exactly follows the task specifications.",
        client=client
    )

    finalizer = agentB

    # Now ask for prompt
    task = read_task_multiline()
    if not task:
        print("No task entered. Exiting.")
        return

    finalizer_type = "HyperAgent" if args.use_hyperagent else "AgentB Last Response"
    run_meta = (
        f"MODEL={args.model}\n"
        f"ARCHITECTURE={args.arch}\n"
        f"PROTOCOL={args.protocol}\n"
        f"ROUNDS={args.rounds}\n"
        f"SYNC_EVERY={args.sync_every}\n"
        f"RANDOM_STEPS={args.steps}\n"
        f"P_SHARE={args.p_share}\n"
        f"SEED={args.seed}\n"
        f"FINALIZER={finalizer_type}\n"
        f"CLIENT(num_ctx={client.num_ctx}, num_predict={client.num_predict}, "
        f"temperature={client.temperature}, top_p={client.top_p})"
    )

    print("\n================= RUN CONFIG =================")
    print(run_meta)
    print(f"\n✓ Architecture: {args.arch}")
    print(f"✓ Protocol: {args.protocol}")
    print(f"✓ Final Answer Method: {'HyperAgent' if args.use_hyperagent else 'AgentB Last Response'}")
    print("\n================= TASK PROMPT =================")
    print(task)

    agentA.reset()
    agentB.reset()
    hyper.reset()

    start = time.time()

    if args.arch == "no_interaction":
        result = arch_no_interaction(
            task, agentA, agentB, finalizer=finalizer, hyper=hyper,
            protocol=args.protocol, run_meta=run_meta, use_hyperagent=args.use_hyperagent
        )

    elif args.arch == "hypermerge":
        result = arch_no_interaction_hypermerge(task, agentA, agentB, hyper)

    elif args.arch == "all_to_all":
        result = arch_all_to_all(
            task, agentA, agentB, finalizer=finalizer, hyper=hyper,
            protocol=args.protocol,
            rounds=args.rounds,
            sync_every=args.sync_every,
            steps=args.steps,
            p_share=args.p_share,
            seed=args.seed,
            run_meta=run_meta,
            use_hyperagent=args.use_hyperagent
        )

    elif args.arch == "star":
        result = arch_star(
            task,
            hub=agentB,
            spoke=agentA,
            finalizer=finalizer,
            hyper=hyper,
            protocol=args.protocol,
            rounds=args.rounds,
            sync_every=args.sync_every,
            run_meta=run_meta,
            use_hyperagent=args.use_hyperagent
        )

    else:
        raise ValueError("Unknown arch")

    elapsed = time.time() - start

    record = {
        "ts": now_iso(),
        "model": args.model,
        "arch": args.arch,
        "protocol": args.protocol,
        "rounds": args.rounds,
        "sync_every": args.sync_every,
        "steps": args.steps,
        "p_share": args.p_share,
        "seed": args.seed,
        "use_hyperagent": args.use_hyperagent,
        "task": task,
        "elapsed_sec": round(elapsed, 3),
        "result": result,
    }
    write_jsonl(args.log, record)

    print("\n================= OUTPUT (TRANSCRIPT) =================")
    for who, text in result.get("transcript", []):
        print(f"\n--- {who} ---\n{text}\n")

    print("\n================= FINAL ANSWER =================")
    print(result.get("final", ""))

    print(f"\nSaved run log to: {args.log}\n")


if __name__ == "__main__":
    main()
