# Architecture + Protocol Combinations Guide

## Compatibility Matrix

Based on the code's `COMPAT` dictionary:

```python
COMPAT = {
    "no_interaction": {"no_comm"},  # Only 1 protocol
    "hypermerge": set(PROTOCOL_CHOICES),  # All protocols (but ignored)
    "all_to_all": set(PROTOCOL_CHOICES),  # All 5 protocols
    "star": {"no_comm", "turn_taking", "solo_sync", "blackboard"},  # 4 protocols (no random)
}
```

---

## ❌ NOT POSSIBLE Combinations

### 1. `no_interaction` + `turn_taking`
- **Why**: `no_interaction` only supports `no_comm`
- **Error**: "No-interaction architecture only supports protocol=no_comm."

### 2. `no_interaction` + `solo_sync`
- **Why**: `no_interaction` only supports `no_comm`
- **Error**: "No-interaction architecture only supports protocol=no_comm."

### 3. `no_interaction` + `random`
- **Why**: `no_interaction` only supports `no_comm`
- **Error**: "No-interaction architecture only supports protocol=no_comm."

### 4. `no_interaction` + `blackboard`
- **Why**: `no_interaction` only supports `no_comm`
- **Error**: "No-interaction architecture only supports protocol=no_comm."

### 5. `star` + `random`
- **Why**: Star architecture doesn't support random protocol
- **Error**: "Star architecture supports protocols: no_comm, turn_taking, solo_sync, blackboard."

---

## ✅ POSSIBLE Combinations (11 Total)

---

## 1. `no_interaction` + `no_comm`

### How It Works:
- Both agents work completely independently
- No communication between agents
- Finalizer synthesizes final answer from both responses

### Execution Flow:
```
Step 1: AgentA responds (no context)
Step 2: AgentB responds (no context)
Step 3: Finalizer synthesizes from both responses
```

### Example:
```
Task: "Design a campus navigation app"

AgentA (Brainstormer):
  → "AR maps, voice navigation, personalized routes..."

AgentB (Critic):
  → "Consider accessibility, offline mode, battery efficiency..."

Finalizer (AgentB):
  → Synthesizes both into: "Practical app with AR maps, 
     voice navigation, offline mode, and accessibility features..."
```

### Total LLM Calls: 3 (AgentA + AgentB + Finalizer)

---

## 2. `hypermerge` + Any Protocol (Protocol Ignored)

### How It Works:
- Protocol selection is **ignored** - always does the same thing
- Both agents work independently
- HyperAgent merges their outputs (different from finalizer)

### Execution Flow:
```
Step 1: AgentA responds (no context)
Step 2: AgentB responds (no context)
Step 3: HyperAgent merges both responses
```

### Example:
```
Task: "Design a campus navigation app"

AgentA:
  → "AR maps, voice navigation, personalized routes..."

AgentB:
  → "Accessibility, offline mode, battery efficiency..."

HyperAgent (Specialized Merger):
  → "Merged solution: AR maps with offline support,
     voice navigation with accessibility, personalized
     routes optimized for battery..."
```

### Key Difference from Finalizer:
- HyperAgent is explicitly told to "merge" and "remove duplicates"
- Finalizer is told to "synthesize best answer" from transcript

### Total LLM Calls: 3 (AgentA + AgentB + HyperAgent)

---

## 3. `all_to_all` + `no_comm`

### How It Works:
- Same as `no_interaction` + `no_comm`
- Agents work independently
- Finalizer synthesizes answer

### Execution Flow:
```
Step 1: AgentA responds (no context)
Step 2: AgentB responds (no context)
Step 3: Finalizer synthesizes from both
```

### Example: Same as `no_interaction` + `no_comm`

### Total LLM Calls: 3

---

## 4. `all_to_all` + `turn_taking`

### How It Works:
- Agents take turns responding
- Each agent sees the full shared transcript
- Immediate back-and-forth communication

### Execution Flow (rounds=2):
```
Round 1:
  AgentA: Responds (sees empty transcript)
  AgentB: Responds (sees AgentA's response)

Round 2:
  AgentA: Responds (sees AgentA R1 + AgentB R1)
  AgentB: Responds (sees all previous responses)

Finalizer: Synthesizes all 4 responses
```

### Example:
```
Task: "Design a campus navigation app"

Round 1:
  AgentA: "I suggest AR maps and voice navigation"
  AgentB: "Good ideas, but consider battery drain. 
           Add offline mode for reliability."

Round 2:
  AgentA: "Building on your feedback, we can use 
           low-power AR and cache maps offline"
  AgentB: "Perfect! Also add accessibility features 
           for voice navigation."

Finalizer: Synthesizes all into final answer
```

### Total LLM Calls: (2 agents × 2 rounds) + 1 = 5

---

## 5. `all_to_all` + `solo_sync`

### How It Works:
- Agents work independently (solo)
- Every `sync_every` rounds, they sync and share work
- After sync, both agents see shared sync board

### Execution Flow (rounds=4, sync_every=2):
```
Round 1:
  AgentA: Works solo (private)
  AgentB: Works solo (private)
  No sync

Round 2:
  AgentA: Works solo (private)
  AgentB: Works solo (private)
  SYNC! → Both see each other's work

Round 3:
  AgentA: Works solo (with sync board info)
  AgentB: Works solo (with sync board info)
  No sync

Round 4:
  AgentA: Works solo (with sync board info)
  AgentB: Works solo (with sync board info)
  SYNC! → Update sync board

Finalizer: Synthesizes all 8 responses
```

### Example:
```
Task: "Design a campus navigation app"

Round 1:
  AgentA (private): "AR maps, voice navigation"
  AgentB (private): "Offline mode, accessibility"

Round 2:
  AgentA (private): "Personalized routes"
  AgentB (private): "Battery optimization"
  SYNC! → Both see: "AR maps, voice, offline, accessibility"

Round 3:
  AgentA (with sync): "Combine AR with offline caching 
                       (from sync: offline mode)"
  AgentB (with sync): "Voice nav with accessibility 
                       (from sync: voice navigation)"

Round 4:
  AgentA: "Final feature: real-time updates"
  AgentB: "Final feature: multi-language support"
  SYNC! → Update sync board

Finalizer: Synthesizes all ideas
```

### Total LLM Calls: (2 agents × 4 rounds) + 1 = 9

---

## 6. `all_to_all` + `random`

### How It Works:
- Randomly picks which agent speaks each step
- Probabilistically shares to shared channel or keeps private
- Unpredictable communication pattern

### Execution Flow (steps=6, p_share=0.6):
```
Step 1: Random pick = AgentA, Share? YES → Shared channel
Step 2: Random pick = AgentB, Share? NO → Private
Step 3: Random pick = AgentA, Share? YES → Shared channel
Step 4: Random pick = AgentB, Share? YES → Shared channel
Step 5: Random pick = AgentA, Share? NO → Private
Step 6: Random pick = AgentB, Share? YES → Shared channel

Finalizer: Synthesizes all 6 responses
```

### Example:
```
Task: "Design a campus navigation app"

Step 1 (AgentA, shared):
  → "AR maps would be great" [Both agents see this]

Step 2 (AgentB, private):
  → "Battery concerns..." [Only AgentB sees this]

Step 3 (AgentA, shared):
  → "Building on shared ideas, add voice nav" 
     [Sees: AR maps from step 1]

Step 4 (AgentB, shared):
  → "Combine with offline mode" 
     [Sees: AR maps + voice nav from shared channel]

Step 5 (AgentA, private):
  → "Personalization features..." 
     [Only AgentA sees this]

Step 6 (AgentB, shared):
  → "Accessibility for voice nav" 
     [Sees: AR maps, voice nav, offline mode]

Finalizer: Synthesizes all (some ideas were shared, some private)
```

### Total LLM Calls: 6 steps + 1 = 7

---

## 7. `all_to_all` + `blackboard`

### How It Works:
- Shared blackboard object
- Each agent reads blackboard, responds, writes to blackboard
- All agents see all blackboard entries

### Execution Flow (rounds=2):
```
Round 1:
  AgentA: Reads blackboard (empty) → Responds → Writes to blackboard
  AgentB: Reads blackboard (has AgentA's note) → Responds → Writes to blackboard

Round 2:
  AgentA: Reads blackboard (has both notes) → Responds → Writes
  AgentB: Reads blackboard (has all notes) → Responds → Writes

Finalizer: Synthesizes all 4 responses
```

### Example:
```
Task: "Design a campus navigation app"

Round 1:
  AgentA reads: "Task: Design campus navigation app"
  AgentA writes: "Feature: AR maps"
  AgentB reads: "Task + AgentA: AR maps"
  AgentB writes: "Feature: Offline mode (complements AR)"

Round 2:
  AgentA reads: "Task + AR maps + Offline mode"
  AgentA writes: "Feature: Voice navigation (works offline)"
  AgentB reads: "Task + AR maps + Offline + Voice"
  AgentB writes: "Feature: Accessibility (for voice nav)"

Finalizer: Synthesizes all features
```

### Total LLM Calls: (2 agents × 2 rounds) + 1 = 5

---

## 8. `star` + `no_comm`

### How It Works:
- Star architecture: Hub (AgentB) and Spoke (AgentA)
- With `no_comm`: Both work independently
- Finalizer synthesizes answer

### Execution Flow:
```
Step 1: Spoke (AgentA) responds (no context)
Step 2: Hub (AgentB) responds (no context)
Step 3: Finalizer synthesizes from both
```

### Example:
```
Task: "Design a campus navigation app"

Spoke (AgentA):
  → "AR maps, voice navigation, personalized routes..."

Hub (AgentB):
  → "Accessibility, offline mode, battery efficiency..."

Finalizer: Synthesizes both
```

### Total LLM Calls: 3

---

## 9. `star` + `turn_taking`

### How It Works:
- Spoke speaks first, Hub responds with direction
- Hub coordinates and gives instructions
- Structured hub-spoke communication

### Execution Flow (rounds=2):
```
Round 1:
  Spoke: Responds (sees hub context)
  Hub: Responds with direction + instruction for spoke

Round 2:
  Spoke: Responds (sees hub context + round 1 conversation)
  Hub: Responds with direction + instruction

Finalizer: Synthesizes all responses
```

### Example:
```
Task: "Design a campus navigation app"

Round 1:
  Spoke (AgentA): "I suggest AR maps and voice navigation"
  Hub (AgentB): "Good start. Focus on: (1) AR with offline 
                 support, (2) Voice with accessibility. 
                 Next: elaborate on AR implementation."

Round 2:
  Spoke (AgentA): "AR implementation: Use low-power AR, 
                   cache 3D models offline, GPS-based tracking"
  Hub (AgentB): "Excellent. Now: (1) Add battery optimization, 
                 (2) Ensure voice nav works offline. 
                 Next: finalize feature list."

Finalizer: Synthesizes coordinated solution
```

### Total LLM Calls: (2 agents × 2 rounds) + 1 = 5

---

## 10. `star` + `solo_sync`

### How It Works:
- Spoke works solo (private context)
- Every `sync_every` rounds, Hub receives sync and coordinates
- Hub provides direction after sync

### Execution Flow (rounds=4, sync_every=2):
```
Round 1:
  Spoke: Works solo (private)
  No sync

Round 2:
  Spoke: Works solo (private)
  SYNC! → Hub receives spoke's work, provides direction

Round 3:
  Spoke: Works solo (private, but has hub's direction from sync)
  No sync

Round 4:
  Spoke: Works solo (private)
  SYNC! → Hub receives updated work, provides direction

Finalizer: Synthesizes all responses
```

### Example:
```
Task: "Design a campus navigation app"

Round 1:
  Spoke (private): "AR maps, voice navigation"

Round 2:
  Spoke (private): "Personalized routes"
  SYNC! → Hub sees: "AR maps, voice nav, personalized routes"
  Hub: "Good progress. Focus on: (1) Offline support for AR,
        (2) Accessibility for voice. Continue solo work."

Round 3:
  Spoke (private, with hub direction): 
    "AR with offline caching (per hub direction),
     Voice with accessibility features"

Round 4:
  Spoke (private): "Battery optimization, multi-language"
  SYNC! → Hub sees all work
  Hub: "Excellent. Finalize: (1) Real-time updates,
        (2) User preferences. Solution is comprehensive."

Finalizer: Synthesizes all
```

### Total LLM Calls: (1 spoke × 4 rounds) + (1 hub × 2 syncs) + 1 = 7

---

## 11. `star` + `blackboard`

### How It Works:
- Shared blackboard
- Spoke reads/writes to blackboard
- Hub reads blackboard and provides coordinated direction

### Execution Flow (rounds=2):
```
Round 1:
  Spoke: Reads blackboard → Responds → Writes to blackboard
  Hub: Reads blackboard → Provides direction → Writes to blackboard

Round 2:
  Spoke: Reads blackboard (has hub's direction) → Responds → Writes
  Hub: Reads blackboard (has spoke's update) → Provides direction → Writes

Finalizer: Synthesizes all responses
```

### Example:
```
Task: "Design a campus navigation app"

Round 1:
  Spoke reads: "Task: Design campus navigation app"
  Spoke writes: "Feature: AR maps"
  Hub reads: "Task + Spoke: AR maps"
  Hub writes: "Direction: Add offline support for AR, 
               next focus on voice navigation"

Round 2:
  Spoke reads: "Task + AR maps + Hub direction"
  Spoke writes: "Feature: Voice navigation with offline support"
  Hub reads: "Task + AR + Voice + Hub direction"
  Hub writes: "Direction: Add accessibility features, 
               finalize with battery optimization"

Finalizer: Synthesizes coordinated solution
```

### Total LLM Calls: (2 agents × 2 rounds) + 1 = 5

---

## Summary Table

| Architecture | Protocol | Possible? | Total LLM Calls (example) |
|--------------|----------|----------|---------------------------|
| no_interaction | no_comm | ✅ | 3 |
| no_interaction | turn_taking | ❌ | - |
| no_interaction | solo_sync | ❌ | - |
| no_interaction | random | ❌ | - |
| no_interaction | blackboard | ❌ | - |
| hypermerge | any | ✅ (ignored) | 3 |
| all_to_all | no_comm | ✅ | 3 |
| all_to_all | turn_taking | ✅ | (2×rounds)+1 |
| all_to_all | solo_sync | ✅ | (2×rounds)+1 |
| all_to_all | random | ✅ | steps+1 |
| all_to_all | blackboard | ✅ | (2×rounds)+1 |
| star | no_comm | ✅ | 3 |
| star | turn_taking | ✅ | (2×rounds)+1 |
| star | solo_sync | ✅ | (spoke×rounds)+(hub×syncs)+1 |
| star | random | ❌ | - |
| star | blackboard | ✅ | (2×rounds)+1 |

---

## Key Differences Between Architectures

### `no_interaction` vs `all_to_all` (with no_comm):
- **Functionally identical** - both do independent work + finalizer
- `all_to_all` is more flexible (can switch to other protocols)

### `hypermerge` vs `all_to_all` (with no_comm):
- **Different merger**: HyperAgent vs Finalizer
- HyperAgent explicitly "merges" and "removes duplicates"
- Finalizer "synthesizes best answer" from transcript

### `all_to_all` vs `star`:
- **all_to_all**: Peer-to-peer, both agents equal
- **star**: Hierarchical, Hub coordinates Spoke
- Star doesn't support `random` (needs structure)

---

This guide covers all possible and impossible combinations with detailed examples!

