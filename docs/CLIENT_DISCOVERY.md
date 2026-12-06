# Client discovery one-pager (fictional client)

**Client:** a software company's support team, about 6 agents, repeat "how do I..." questions are most of the volume.

**Pain:** slow first responses, different agents give different answers, nobody measures answer quality.

**Questions I would ask in discovery**
1. Which 20 questions make up most of your volume? Can I see 200 real tickets?
2. What is the cost of a wrong answer, by category (billing, security, how-to)?
3. Who owns the docs, and how often do they change?
4. Which questions must always go to a human?
5. What does "good" look like: first-response time, resolution rate, CSAT?

**Proposed rollout**
- Week 1: build an eval set from real tickets, measure the current baseline.
- Week 2: assistant in "suggest only" mode for agents, with citations.
- Week 3: auto-answer the categories where test accuracy clears the agreed bar, everything else to review.
- Ongoing: review queue feeds new docs and new eval questions.

**Success measures:** wrong-answer rate under an agreed ceiling, share of tickets deflected, reviewer time per queued item.

**Risks:** stale docs, confident wrong answers, reviewers ignoring the queue.
