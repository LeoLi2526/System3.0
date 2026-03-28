# Draft Paper Sections for UIST 2026

## Abstract

Modern in-vehicle systems increasingly mediate user requests through speech input, language-based agents, reminders, and contextual services, yet their user interfaces are still often presented as static screens with limited adaptation to driving demand. This mismatch is problematic because drivers’ available attention, task urgency, and privacy requirements vary continuously over time. We present a scene-driven adaptive in-vehicle interface that translates runtime system context into dynamic UI configurations for memory and reminder interactions. Our approach synthesizes heterogeneous runtime signals—including user input, normalized agent output, driving state, privacy requirements, reminder urgency, and conflict status—into a unified scene model that determines layout, interaction modality, information density, and disclosure level. The system further applies an attention-aware interaction downgrading strategy that progressively shifts the interface from rich, touch-accessible views in parked conditions to compressed, glanceable, or voice-first representations during driving. We instantiate this approach in an end-to-end prototype that supports four representative scenarios: driving-time inspiration capture, low-speed notebook review, verified long-term memo retrieval, and safety-prioritized proactive reminders. This work argues for treating runtime scene synthesis as an explicit bridge between AI-mediated system output and safe, task-appropriate in-vehicle interaction.

## 1. Introduction

Automotive interfaces are increasingly expected to support rich, continuously available information work. In addition to navigation and media control, drivers now interact with systems that capture spoken notes, retrieve personal records, issue reminders, summarize content, and coordinate multiple contextual services. At the same time, the driving environment imposes strong and rapidly changing attention constraints. A user may briefly record an idea while driving at speed, review a structured note during low-speed traffic, inspect a sensitive long-term memo only when parked, or receive a proactive reminder whose timing and presentation should depend on both urgency and driving safety. These situations reveal a central design problem: the same underlying system capability should not always produce the same interface.

Existing in-vehicle interfaces often rely on fixed screens, fixed disclosure policies, or coarse application-level switching. Such designs are ill-suited to AI-mediated workflows, where output content, task semantics, privacy sensitivity, and user goals are not known in advance and may change from one interaction to the next. In these settings, simply rendering raw agent output on a predefined screen is insufficient. The system must decide what should be shown, how much should be shown, whether touch interaction should be available, and when content should be delayed, summarized, masked, or delegated to voice.

In this paper, we frame the problem as one of **runtime scene synthesis for adaptive in-vehicle UI**. Rather than treating the interface as a static shell around memory and reminder functions, we treat it as a dynamically reconfigurable presentation layer driven by runtime context. The key idea is to translate heterogeneous signals—user input, agent-produced memo content, driving state, urgency, privacy level, and conflict status—into a unified scene representation that can be rendered consistently across different driving conditions. This scene model serves as an explicit intermediate layer between backend intelligence and frontend presentation. It makes the adaptation logic interpretable, composable, and directly actionable by the rendering layer.

Our prototype demonstrates this idea through a complete pipeline. The system normalizes raw memo outputs into standardized task representations, interprets driving state from speed-related data, synthesizes a scene object containing layout and interaction directives, and exposes the resulting state to the interface layer. The interface then renders directly from this scene object rather than inferring task logic independently. This architecture enables continuous reconfiguration of layout mode, interaction mode, information disclosure, and action hints while preserving a unified interaction model across different task types.

The prototype focuses on memory and reminder interactions because they exhibit a particularly challenging combination of temporal variability, privacy sensitivity, and attention constraints. We support four representative scenarios: brief inspiration capture while driving, notebook-style review under low-speed or parked conditions, verified retrieval of sensitive long-term memos, and proactive reminders that prioritize safe timing and low-distraction presentation. Across these scenarios, the contribution is not merely a set of specialized screens. Instead, it is a mechanism for converting runtime semantic state into safe, task-appropriate, and explainable interface configurations.

This paper makes the following contributions:

1. We present a **scene-driven adaptive in-vehicle UI framework** that translates runtime system input/output context into executable UI configurations.
2. We introduce an **attention-aware interaction downgrading strategy** that adapts layout, interaction modality, and information density across parked, low-speed, and driving conditions.
3. We describe a **safety- and privacy-preserving information transformation layer** that reformulates raw task content into summaries, structured notes, masked views, and proactive reminder cues.
4. We instantiate the full pipeline in an end-to-end prototype that unifies four representative memory and reminder scenarios within a common runtime rendering architecture.

## 2. Related Work

### 2.1 In-Vehicle HMI and Attention-Constrained Interaction

Research on in-vehicle human-machine interaction has long emphasized the safety implications of visual demand, manual demand, and driver distraction. A central lesson from this body of work is that interaction techniques for vehicles must be designed around fluctuating attention availability rather than around feature completeness alone. This motivates interaction strategies that reduce display complexity, limit manual input, and favor low-distraction presentation during active driving.

Our work builds on this perspective but addresses a different layer of the problem. Rather than proposing a single low-distraction widget or a single notification design, we focus on how a runtime system can continuously reconfigure an interface across multiple task types. The contribution is therefore not only an interaction technique for a specific task, but a scene-level orchestration approach that maps contextual conditions into layout, disclosure, and modality decisions.

### 2.2 Context-Aware and Adaptive Interfaces

Adaptive interfaces and context-aware systems have explored how user state, environment, and task conditions can influence what information is presented and how interaction is organized. Within automotive settings, such adaptation is especially important because available attention changes with speed, road conditions, and interaction timing. Prior work has motivated the importance of adaptation, but many practical systems still expose only limited or application-specific forms of context sensitivity.

Our approach extends this line of work by treating adaptation as a structured runtime translation problem. Instead of directly hard-coding view changes in the interface layer, we synthesize a unified scene object that carries explicit fields for `layout_mode`, `attention_mode`, `interaction_mode`, `privacy_level`, `action_hints`, and auxiliary cards. This abstraction allows the adaptation policy to remain interpretable while supporting heterogeneous tasks under a common rendering framework.

### 2.3 Voice Interfaces and Multimodal Automotive Interaction

Voice interaction is a common strategy for reducing manual demand in cars, especially for short commands, note capture, and reminder acknowledgment. However, voice alone is not always sufficient. Drivers may need lightweight visual confirmation, delayed follow-up access, or richer interaction once attention becomes available again. Effective automotive interaction therefore often requires coordinated shifts between voice, touch, and glanceable visual support rather than commitment to a single modality.

Our system adopts this multimodal view. In high-demand driving conditions, the interface moves toward voice-only or voice-first interaction. In low-speed and parked conditions, the same underlying task can be re-presented with richer visual structure and greater interaction capability. This graded downgrade-and-restore mechanism is central to our design and allows the system to preserve both safety and task continuity.

### 2.4 AI-Mediated Interfaces and Agent Output Presentation

Recent interactive systems increasingly rely on language models or agent-like runtime components to parse user requests, generate structured results, and mediate task execution. This trend raises a new interface challenge: agent outputs are semantically rich but often unsuitable for direct presentation, especially in constrained environments such as vehicles. Raw generated content may be verbose, sensitive, poorly prioritized, or mismatched to current user attention.

Our work contributes a concrete response to this challenge in the automotive domain. We treat AI-produced and system-produced outputs not as final UI content, but as intermediate semantic material that must undergo normalization, prioritization, masking, summarization, and scene synthesis before presentation. In this sense, the system can be understood as an interface orchestration layer between runtime intelligence and safe human interaction.

### 2.5 Personal Information Management and Reminder Systems in Mobile Contexts

Memory capture, personal note management, and reminders are well-established interaction domains, but their use inside vehicles introduces distinctive constraints. A reminder that is useful in a phone or desktop setting may be distracting in a moving vehicle. A note retrieval task may be harmless when parked but inappropriate when sensitive information could be exposed during driving. These tasks therefore provide a strong testbed for adaptive automotive interfaces.

We focus on memory and reminder interactions not because they are the only relevant in-vehicle tasks, but because they require the system to jointly reason about urgency, privacy, timing, and available attention. The resulting design principles are likely applicable beyond memos, including notifications, communication summaries, and other agent-mediated vehicle information tasks.

## 3. System Overview

The system is organized as a pipeline that converts runtime inputs into adaptive interface states:

1. **Multi-source runtime input.** The system receives user text or speech-derived input, memo extraction results, reminder information, driving data, camera or environment data, and conflict information.
2. **Semantic normalization.** Raw outputs are transformed into standardized memo representations with task type, title, privacy level, structured points, expiry hints, and UI-related metadata.
3. **Driving context interpretation.** Speed-related signals are converted into a compact driving-state model that estimates available attention and permissible interaction.
4. **Scene synthesis.** Memo state, driving state, urgency, privacy, and conflict information are fused into a unified scene object.
5. **Adaptive rendering.** The interface renders layout, cards, actions, and disclosure directly from the scene object.
6. **Feedback loop.** User actions such as verify, delay, done, or rebuild-scene feed back into the runtime state and trigger scene regeneration.

This architecture is directly reflected in the implementation. The task normalization layer standardizes content, the driving-context interpreter estimates current driving state and recommends layout, the reminder scheduler computes reminder-specific state, and the scene orchestration layer aggregates these components into a unified scene object. A lightweight runtime service exposes the synthesized state to the interactive prototype. The presentation layer then treats the scene representation as the primary source of truth and updates the interface through scene-driven rendering rather than local business inference.

## 4. Runtime Scene Model

The core design abstraction is the **runtime scene model**, which serves as the interface contract between system reasoning and interface rendering. At each time step $t$, the system synthesizes a context state $S_t$ from user input, task semantics, and driving context:

$$
S_t = f(I_t, O_t, D_t, U_t)
$$

where $I_t$ denotes user input, $O_t$ denotes normalized system or agent output, $D_t$ denotes driving and environmental context, and $U_t$ denotes current user intent or interaction state.

The interface-facing configuration is then produced as:

$$
UI_t = g(S_t) = \{layout, interaction, disclosure, prompts, actions\}
$$

In the implementation, this abstraction is realized by `UISceneService.build_scene_from_record(...)`, which produces a scene object containing at least the following fields:

- `scene_id`
- `scene_type`
- `driving_state`
- `attention_mode`
- `layout_mode`
- `interaction_mode`
- `priority`
- `privacy_level`
- `primary_card`
- `secondary_cards`
- `action_hints`
- `status_flags`
- `memo`

This representation is important for three reasons. First, it decouples interface rendering from raw task-processing details. Second, it makes adaptation decisions explicit and inspectable. Third, it allows the same rendering system to support multiple task types without requiring application-specific view logic in each case.

## 5. Task Normalization and Information Transformation

Raw memo and reminder outputs are rarely suitable for direct presentation in a vehicle. They may contain excessive detail, inconsistent structure, or sensitive content. We therefore introduce a task normalization layer that transforms raw records into a stable intermediate representation before scene synthesis.

In the current implementation, `MemoViewModelService.build_standard_memo(...)` produces a normalized memo with fields such as `title`, `memo_mode`, `importance`, `priority_score`, `privacy_level`, `content_masked`, `content_full`, `structured_points`, `highlight_terms`, `expiry_hint`, and `ui_meta`. This transformation supports several design goals.

### 5.1 Memo Type Unification

The system unifies four task forms under a common model:

- `inspiration`
- `notebook`
- `long_term`
- `reminder`

This unification allows the rendering pipeline to vary presentation while preserving a shared interaction structure. For example, all tasks can be represented by a primary card and optional secondary cards, but the card content, disclosure policy, and available actions differ by `memo_mode`.

### 5.2 Title Compression and Semantic Summarization

For driving-time interaction, long content must be condensed into a lightweight visual anchor. The normalization layer therefore derives short titles and tags from memo content. This is especially visible in the inspiration scenario, where the UI emphasizes a concise title together with time and location while hiding detailed content by default.

### 5.3 Structured Notes for Review Tasks

Notebook-like content often originates from spoken or loosely formatted input. To improve later review, the system extracts `structured_points` and `highlight_terms`, allowing the UI to present longer notes as skimmable bullet points rather than unstructured text. This directly supports low-speed and parked review conditions, where comprehension is important but attention may still be limited.

### 5.4 Privacy-Preserving Transformation

Long-term memos frequently contain sensitive material such as credentials, personal identifiers, or account information. The normalization layer detects sensitive patterns and produces masked content together with explicit metadata such as `verification_required` and `masked_fields`. This allows the UI to default to partial disclosure and require an explicit verification step before revealing full content.

### 5.5 Time-Sensitive Hints

The system also derives expiry-related cues and reminder-specific information such as trigger timing, ETA-related text, and weather hints. These additions do not merely decorate the UI; they support contextually useful summarization so that time-critical tasks can be understood with minimal scanning effort.

## 6. Driving Context Interpretation

Adaptive in-vehicle interfaces require a compact but operational account of user attention. Rather than estimating attention through a complex cognitive model, the current prototype uses a pragmatic driving-state abstraction with three states: `parked`, `low_speed`, and `driving`.

`DrivingSceneService.resolve_driving_state(...)` derives this state from speed-related signals and maps it to corresponding interaction constraints:

- `parked` -> `attention_mode = full`, `interaction_mode = voice_and_touch`
- `low_speed` -> `attention_mode = minimal`, `interaction_mode = voice_only`
- `driving` -> `attention_mode = voice_only`, `interaction_mode = voice_only`

This interpretation is then used by `recommend_layout(...)` to select suitable layout modes. For example:

- inspiration during driving -> `top_banner`
- notebook during parked conditions -> `fullscreen`
- notebook during low speed -> `right_panel`
- long-term memo while parked -> `center_modal`
- long-term memo while not parked -> `voice_only`
- reminder during driving -> `voice_only`

Although rule-based, this design captures an important systems principle: adaptation decisions should be grounded in a small number of explicit, renderable state variables rather than being distributed implicitly across the interface layer. This makes the behavior easier to audit, revise, and explain.

## 7. Attention-Aware UI Reconfiguration

The central interaction mechanism of the system is **attention-aware UI reconfiguration**. As driving demand increases, the system progressively reduces visual complexity, manual operability, and information exposure. As attention becomes available again, richer representations are restored.

This strategy can be understood as a controlled degradation process along three dimensions.

### 7.1 Layout Degradation

The interface supports multiple layout modes, including `top_banner`, `right_panel`, `center_modal`, `fullscreen`, and `voice_only`. These are not cosmetic variants; they encode how much screen area may be occupied and how intrusive the interface may become. A driving-time inspiration memo appears as a compressed top banner, while a notebook under parked conditions may expand into a richer fullscreen representation.

### 7.2 Interaction Downgrading

Touch interaction is progressively restricted as attention decreases. In parked conditions, the system may allow editing, direct verification, and richer browsing. In low-speed and driving states, touch is reduced or removed, with voice becoming the primary or only interaction channel. This is also reflected in action hints generated by `UISceneService`, such as voice-triggered expansion for inspiration notes, parked-only editing for notebook entries, and voice-only acknowledgment for reminders in driving conditions.

### 7.3 Information Disclosure Control

The system changes not only where information is shown, but what information is shown. In high-demand states, displays emphasize confirmation, timing, and minimal semantic anchors. Full content may be delayed, summarized, or hidden. Sensitive information may remain masked even after retrieval until verification occurs. This design treats disclosure as a runtime variable rather than a fixed property of a view.

## 8. Adaptive Rendering Architecture

The prototype implements a scene-driven rendering strategy. Rather than maintaining separate application pages with independent logic, it continuously reacts to the current scene state. The rendering layer selects presentation branches based on `primary_card.card_type`, while the surrounding view structure updates according to `layout_mode` and `driving_state`. As a result, interface presentation remains tightly aligned with scene synthesis.

The rendering layer currently supports at least four primary-card families:

- `memo_inspiration`
- `memo_notebook`
- `long_term_memo`
- `system_reminder`

Each renderer consumes the shared scene structure but presents distinct information priorities. Secondary cards expose auxiliary information such as conflict summaries and expiry hints, while status flags indicate cross-cutting constraints such as verification requirements or delayed reminders. This design preserves consistency without collapsing task-specific differences.

The architecture also supports closed-loop interaction. Verification requests, reminder actions, and explicit scene rebuilding all feed back into the runtime system through dedicated interaction channels. The result is a runtime cycle in which user actions update system state and the updated scene is immediately reflected in the interface.

## 9. Representative Interaction Scenarios

To demonstrate the generality of the scene model, we instantiate the system in four representative scenarios.

### 9.1 Driving-Time Inspiration Capture

In this scenario, the user quickly records an idea while actively driving. The system classifies the content as `memo_mode = inspiration`, detects `driving_state = driving`, and synthesizes a compact scene with `layout_mode = top_banner` and `interaction_mode = voice_only`. The interface presents only a concise title, time, and location, while detailed content remains hidden unless explicitly requested. This design preserves a lightweight visual anchor confirming successful capture without requiring manual interaction or sustained visual attention.

### 9.2 Notebook Review in Low-Speed or Parked Conditions

When the content is better characterized as a notebook-style record, the system favors higher-density presentation. Under `low_speed`, the interface uses a `right_panel` layout with structured points and read-oriented presentation. Under `parked`, the same task can expand to a `fullscreen` layout with editing capability. This scenario illustrates how the same underlying memo can be re-rendered at different levels of richness depending on driving context.

### 9.3 Verified Long-Term Memo Retrieval

Long-term memos are user-initiated retrieval tasks that often involve sensitive information. When such a memo is requested, the system presents a centered modal in parked conditions, with masked content and an explicit verification path for full disclosure. If the user is not parked, the system restricts the interaction to voice-oriented or read-only presentation. This scenario demonstrates how the scene model combines privacy requirements and driving state to determine both layout and disclosure policy.

### 9.4 Safety-Prioritized Proactive Reminders

Reminders differ from memo retrieval because they are system-initiated and time-sensitive. The reminder scheduling component computes urgency, delay conditions, and action affordances, while scene synthesis determines whether the reminder should appear visually or remain voice-first. During active driving, non-critical reminders can be delayed until parked or presented only through voice acknowledgment. In safer conditions, the interface can expose quick actions such as done or delay. This scenario highlights the importance of adapting not only content format but also trigger timing and action availability.

## 10. Implementation Notes

The current prototype is implemented as a lightweight end-to-end interactive system. A minimal runtime service hosts the interactive view and state-exchange mechanisms using lightweight server components. The user-facing layer is realized as a single-page interface, while the underlying system provides scene generation and record retrieval. This implementation choice keeps the architectural contribution visible: the novelty lies in runtime scene synthesis and adaptive rendering, not in dependence on a particular interface framework.

The prototype also preserves a clear separation of concerns that is useful for research systems. Task normalization, driving interpretation, reminder scheduling, scene synthesis, rendering, and interaction control remain modular. This makes it feasible to refine adaptation policies, replace rule-based components, or incorporate more advanced sensing and learning methods in future iterations without changing the scene-driven interface contract.

## 11. Scope and Positioning

This work should be understood as a systems-and-interaction contribution rather than as a memo application or a pure AI runtime. The prototype uses memory and reminder tasks as a concrete domain, but the broader contribution is a generalizable mechanism for translating runtime context into adaptive in-vehicle interface states. The key design argument is that, in automotive settings, system intelligence becomes useful only when paired with an explicit scene abstraction that can safely regulate layout, interaction, and information disclosure under changing attention conditions.

## Note on References

This draft intentionally does not insert any unverified citations. Verified literature references can be added later during revision.
