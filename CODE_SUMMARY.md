# Multi-Agent LLM System - Complete Code Summary

## Overview
This is a multi-agent LLM collaboration system that allows two AI agents (AgentA and AgentB) to work together on tasks using different communication patterns and architectures. The system uses Ollama (local LLM server) with Mistral model, where both agents share the same model instance but have different system prompts (personas).

---

## System Architecture Components

### 1. **Model Backend: Ollama**
- **What it is**: Ollama is a local LLM server that runs models on your laptop
- **Default Model**: `mistral:7b-instruct` (Mistral 7B Instruct model)
- **Connection**: HTTP API at `http://localhost:11434/api/chat`
- **Key Point**: Both agents use the SAME Ollama instance and SAME model - they're not separate models, just different system prompts

### 2. **Agent Creation**
- **AgentA**: "Brainstormer" - Creative, generates diverse ideas
- **AgentB**: "Critic/Improver" - Practical, identifies flaws and improvements
- **HyperAgent**: Used only in hypermerge architecture to merge outputs
- **Finalizer**: AgentB by default - synthesizes final answer from transcript

### 3. **Architectures** (Communication Topologies)
1. **no_interaction**: Agents work completely independently
2. **hypermerge**: Agents work independently, then HyperAgent merges their outputs
3. **all_to_all**: Both agents can communicate bidirectionally
4. **star**: Hub/spoke pattern (AgentB=Hub, AgentA=Spoke)

### 4. **Protocols** (Interaction Patterns)
1. **no_comm**: No communication between agents
2. **turn_taking**: Immediate back-and-forth, shared transcript each round
3. **solo_sync**: Solo ideation + periodic synchronization
4. **random**: Random communication with probability-based sharing
5. **blackboard**: Async read/write via shared blackboard

---

## Input System: Defaults vs User Inputs

### **Always Set (Defaults - Not Asked)**
These parameters have default values and are **NEVER asked from user** in interactive mode:

1. **Model**: `mistral:7b-instruct` (default)
   - Can be changed via CLI: `--model model_name`
   - Not asked interactively

2. **Client Parameters** (Hardcoded):
   - `num_ctx = 4096` (context window size)
   - `num_predict = 384` (max tokens to generate)
   - `temperature = 0.6` (creativity level)
   - `top_p = 0.9` (nucleus sampling)
   - **These are NEVER asked - always use these defaults**

3. **Log File**: `runs.jsonl` (default)
   - Can be changed via CLI: `--log filename.jsonl`
   - Not asked interactively

### **Conditionally Asked (Based on Architecture/Protocol)**

The system uses **smart conditional prompting** - it only asks for parameters that are actually needed:

#### **1. Architecture Selection** (ALWAYS ASKED)
- **Prompt**: "Select architecture (1/2/3/4):"
- **Options**: 
  - 1 = no_interaction
  - 2 = hypermerge
  - 3 = all_to_all
  - 4 = star
- **When**: Always asked in interactive mode

#### **2. Protocol Selection** (ALWAYS ASKED)
- **Prompt**: "Select protocol (1/2/3/4/5):"
- **Options**:
  - 1 = no_comm
  - 2 = turn_taking
  - 3 = solo_sync
  - 4 = random
  - 5 = blackboard
- **When**: Always asked, but validates compatibility with chosen architecture
- **Validation**: If incompatible, asks again (e.g., random protocol not allowed for no_interaction)

#### **3. Rounds** (CONDITIONALLY ASKED)
- **Prompt**: "Rounds [2]:"
- **Default**: 2
- **Range**: 1-20
- **When Asked**: Only if:
  - Architecture is `all_to_all` OR `star`
  - AND Protocol is `turn_taking` OR `solo_sync` OR `blackboard`
- **Not Asked For**: 
  - `no_interaction` architecture (doesn't use rounds)
  - `hypermerge` architecture (doesn't use rounds)
  - `random` protocol (uses `steps` instead)

#### **4. Sync Every** (CONDITIONALLY ASKED)
- **Prompt**: "Sync every N rounds [2]:"
- **Default**: 2
- **Range**: 1-20
- **When Asked**: Only if Protocol is `solo_sync`
- **Not Asked For**: Any other protocol

#### **5. Random Steps** (CONDITIONALLY ASKED)
- **Prompt**: "Random steps [6]:"
- **Default**: 6
- **Range**: 1-50
- **When Asked**: Only if Protocol is `random`
- **Not Asked For**: Any other protocol

#### **6. P_Share** (CONDITIONALLY ASKED)
- **Prompt**: "Probability of sharing to shared channel (p_share) [0.6]:"
- **Default**: 0.6
- **Range**: 0.0-1.0
- **When Asked**: Only if Protocol is `random`
- **Not Asked For**: Any other protocol

#### **7. Random Seed** (CONDITIONALLY ASKED)
- **Prompt**: "Random seed [7]:"
- **Default**: 7
- **Range**: 0-10000
- **When Asked**: Only if Protocol is `random`
- **Not Asked For**: Any other protocol

#### **8. Task Prompt** (ALWAYS ASKED)
- **Prompt**: "Enter your task prompt. Type END on a new line to finish:"
- **When**: Always asked at the end, after all configuration
- **Format**: Multi-line input until user types "END"

---

## Why Your Output Shows Unused Parameters

In your example output:
```
ROUNDS=2
SYNC_EVERY=2
RANDOM_STEPS=6
P_SHARE=0.6
SEED=7
```

**Why these appear even though you chose `no_interaction` + `no_comm`:**

1. **Default Values Always Set**: The code sets default values for ALL parameters (lines 128-132) regardless of whether they'll be used
2. **All Values in Config**: The `run_meta` string (lines 537-548) always prints ALL parameters, even unused ones
3. **No Filtering**: The code doesn't filter out unused parameters from the display

**What Actually Happened:**
- You selected `no_interaction` + `no_comm`
- System did NOT ask for rounds, sync_every, steps, p_share, or seed (because they're not needed)
- But defaults (2, 2, 6, 0.6, 7) were still set and displayed
- These values were **completely ignored** during execution

**What Was Actually Used:**
- Architecture: `no_interaction`
- Protocol: `no_comm`
- Task: Your campus navigation prompt
- Model: `mistral:7b-instruct`
- Client settings: (num_ctx=4096, num_predict=384, temperature=0.6, top_p=0.9)

---

## Execution Flow for Your Example

### Step 1: Interactive Configuration
1. System shows capabilities menu
2. You select: Architecture = 1 (no_interaction)
3. System shows: "Allowed protocols for no_interaction: no_comm"
4. You try: Protocol = 4 (random) → **REJECTED** (not compatible)
5. You select: Protocol = 1 (no_comm) → **ACCEPTED**
6. System checks: Does this need rounds? → NO (no_interaction doesn't use rounds)
7. System checks: Does this need sync_every? → NO (not solo_sync)
8. System checks: Does this need random params? → NO (not random protocol)
9. **Result**: No additional prompts shown, defaults used for unused params

### Step 2: Task Input
10. System prompts: "Enter your task prompt..."
11. You enter: Campus navigation task
12. You type: "END"

### Step 3: Agent Creation
13. System creates OllamaClient with default model
14. System creates AgentA (Brainstormer)
15. System creates AgentB (Critic/Improver)
16. System sets finalizer = AgentB

### Step 4: Execution
17. System calls `arch_no_interaction()`
18. Which calls `protocol_no_comm([agentA, agentB], task)`
19. **Protocol Execution**:
    - Loop through agents once (no rounds loop)
    - AgentA.respond(task) → Gets response
    - AgentB.respond(task) → Gets response
    - Returns transcript with 2 entries
20. System calls `finalize_from_transcript(agentB, task, transcript, run_meta)`
21. Finalizer synthesizes final answer from both agents' responses

### Step 5: Output
22. System prints transcript (AgentA and AgentB responses)
23. System prints final answer (synthesized by AgentB)
24. System saves to `runs.jsonl`

---

## Detailed Protocol Behaviors

### **no_comm Protocol**
- **Rounds**: N/A (single pass)
- **Execution**: Each agent responds once, independently
- **Total LLM Calls**: 2 (AgentA + AgentB) + 1 (Finalizer) = 3 calls
- **Context Sharing**: None

### **turn_taking Protocol**
- **Rounds**: User-specified (default 2)
- **Execution**: 
  - Round 1: AgentA responds (sees empty shared transcript)
  - Round 1: AgentB responds (sees AgentA's response)
  - Round 2: AgentA responds (sees AgentA+AgentB from round 1)
  - Round 2: AgentB responds (sees all previous responses)
  - ... continues for N rounds
- **Total LLM Calls**: (2 agents × N rounds) + 1 (Finalizer)
- **Context Sharing**: Full shared transcript, updated each turn

### **solo_sync Protocol**
- **Rounds**: User-specified (default 2)
- **Sync Every**: User-specified (default 2)
- **Execution**:
  - Each agent works solo (private context)
  - Every `sync_every` rounds, they sync (share recent work)
  - After sync, both agents see shared sync board
  - Continue working with sync info
- **Total LLM Calls**: (2 agents × N rounds) + 1 (Finalizer)
- **Context Sharing**: Private until sync, then shared sync board

### **random Protocol**
- **Steps**: User-specified (default 6)
- **P_Share**: User-specified (default 0.6)
- **Seed**: User-specified (default 7)
- **Execution**:
  - Randomly picks which agent speaks each step
  - With probability `p_share`, message goes to shared channel
  - Otherwise, stays in agent's private channel
- **Total LLM Calls**: N steps (random agent each time) + 1 (Finalizer)
- **Context Sharing**: Probabilistic (shared vs private)

### **blackboard Protocol**
- **Rounds**: User-specified (default 2)
- **Execution**:
  - Shared blackboard object
  - Each round, each agent reads blackboard, responds, writes to blackboard
  - All agents see all blackboard entries
- **Total LLM Calls**: (2 agents × N rounds) + 1 (Finalizer)
- **Context Sharing**: Full blackboard (all entries visible)

---

## Command Line Interface (Alternative to Interactive)

Instead of interactive prompts, you can pass everything via CLI:

```bash
python multiagent_runner.py \
  --arch all_to_all \
  --protocol solo_sync \
  --rounds 6 \
  --sync_every 2 \
  --model mistral:7b-instruct \
  --log my_run.jsonl
```

**All Parameters Available via CLI:**
- `--arch`: Architecture choice
- `--protocol`: Protocol choice
- `--rounds`: Number of rounds (default: 2)
- `--sync_every`: Sync frequency (default: 2)
- `--steps`: Random steps (default: 6)
- `--p_share`: Share probability (default: 0.6)
- `--seed`: Random seed (default: 7)
- `--model`: Model name (default: mistral:7b-instruct)
- `--log`: Log file (default: runs.jsonl)
- `--interactive`: Force interactive mode even with CLI args

**If you provide `--arch` and `--protocol` via CLI, the system skips interactive prompts and goes straight to task input.**

---

## Key Design Decisions

1. **Same Model, Different Prompts**: Both agents use same Ollama model instance but different system prompts create different behaviors

2. **Conditional Prompting**: System only asks for parameters that are actually needed based on architecture/protocol combination

3. **Default Values**: All parameters have defaults, so system can run even if user doesn't provide values

4. **Always Display All**: Run config shows all parameters (even unused ones) for transparency and debugging

5. **Finalizer Pattern**: Always uses a finalizer agent to synthesize a single answer from multi-agent transcript

6. **Compatibility Matrix**: Enforces which protocols work with which architectures (prevents invalid combinations)

---

## Common Questions Answered

**Q: Why does it show ROUNDS=2 when I chose no_interaction?**
A: Default value is always set and displayed, but it's ignored for no_interaction architecture.

**Q: How many times does each agent respond in no_interaction?**
A: Once each. No rounds concept - just one response per agent.

**Q: Can I use random protocol with no_interaction?**
A: No. The compatibility matrix prevents this. System will reject and ask again.

**Q: What if Ollama isn't running?**
A: The script will fail with connection error. You need to run `ollama serve` first.

**Q: Are the two agents using different models?**
A: No. Same model (mistral:7b-instruct), same Ollama instance. Different system prompts create different behaviors.

**Q: How does finalizer work?**
A: Finalizer (AgentB by default) receives the full transcript of all agent interactions and is instructed to synthesize a single best answer without repeating the transcript.

---

## Summary Table: What Gets Asked When

| Parameter | When Asked | Default | Used By |
|-----------|------------|---------|---------|
| Architecture | Always (interactive) | - | All |
| Protocol | Always (interactive) | - | All |
| Rounds | all_to_all/star + turn_taking/solo_sync/blackboard | 2 | turn_taking, solo_sync, blackboard |
| Sync Every | solo_sync protocol | 2 | solo_sync only |
| Random Steps | random protocol | 6 | random only |
| P_Share | random protocol | 0.6 | random only |
| Random Seed | random protocol | 7 | random only |
| Task | Always | - | All |
| Model | Never (CLI only) | mistral:7b-instruct | All |
| Client Params | Never | Hardcoded | All |

---

This summary covers all aspects of the codebase, input handling, execution flow, and design decisions. Use it to explain the system comprehensively.

