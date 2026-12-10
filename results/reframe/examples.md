# Reframing examples

Data: Sharma et al. 2023 (ACL), CC BY-NC-ND 4.0 - quoted for evaluation only, not redistributed.

## Showcase: the same thought, four prompting strategies + the expert reference

### Item 203

- **Situation:** My dad is in the next room in his hospice bed and im afraid of not doing everything right.
- **Thought:** Am I doing enough

- **R0 zero-shot:** I am doing my best to be present for my dad during this difficult time, and that presence is what matters most right now. It is okay to feel uncertain because this situation is incredibly hard, but I can focus on small, concrete actions like holding his hand or simply sitting with him. These acts of love are sufficient and meaningful, even if they don't feel like "enough" in the moment.
- **R1 few-shot kNN:** My presence and love are the most important contributions I can make right now, rather than a checklist of tasks. It is realistic to accept that my capacity is limited by his condition and my own emotional state, so focusing on being present is enough. I can honor him simply by sitting with him and acknowledging our shared moment, which is an actionable way to show care without needing to "do" more.
- **R2 DoT-guided:** I am allowing my anxiety to falsely signal that I am failing, when in reality my presence and care are exactly what my father needs right now. Instead of demanding perfection, I will accept that "enough" means being present and loving, trusting the hospice team to handle the medical aspects while I focus on connection. It is okay to feel unsure because this is a difficult situation, and my effort to be there is already a meaningful act of love. _(traps: Emotional Reasoning, All-or-Nothing Thinking, Should Statements)_
- **R3 DoT + kNN ★:** My anxiety is a natural response to the high stakes of hospice care, but feeling afraid does not mean I am failing. I am present and loving, which is what matters most, rather than trying to meet an impossible standard of perfection. It is okay to accept that I am doing my best with limited control over medical outcomes. _(traps: Emotional Reasoning, All-or-Nothing Thinking, Should Statements)_
- **Expert reference (human):** I care about my dad a lot and and I want to do what's best for him. I might not be perfect all the time, but I know I'm doing the best I can.

### Item 266

- **Situation:** Someone pushed me and made me bleed
- **Thought:** I feel like people out there try to take advantage of me and also betray me .

- **R0 zero-shot:** It is completely understandable to feel vulnerable and angry after being physically hurt by someone; this incident was a violation of my safety, not a reflection of my worth or a universal truth about everyone. While I cannot control others' actions, I can take concrete steps to protect myself by setting firmer boundaries and seeking support from trusted friends or professionals to ensure I feel safe moving forward.
- **R1 few-shot kNN:** This was a violent and violating experience, and my feelings of betrayal are a valid response to being hurt. While this incident makes me feel unsafe, I can focus on immediate steps like seeking medical care and reporting the assault rather than assuming everyone is out to harm me. I will prioritize my safety and support systems right now to help process this trauma.
- **R2 DoT-guided:** One specific person’s aggressive action caused me harm, which is a painful and valid reason to feel vulnerable, but it does not prove that everyone out there intends to betray or take advantage of me. I can acknowledge this single incident as an exception rather than the rule, allowing myself to be cautious with strangers while still recognizing that many people are neutral or safe. _(traps: Overgeneralization, Emotional Reasoning)_
- **R3 DoT + kNN ★:** One specific person pushed me and caused physical harm, which was a painful and violating experience. While I feel vulnerable and suspect malicious intent, this single event does not prove that everyone is out to take advantage of or betray me. I can acknowledge my hurt and need for safety without assuming universal danger, focusing instead on seeking support from trusted individuals who have shown care in the past. _(traps: Overgeneralization, Emotional Reasoning, Mind Reading)_
- **Expert reference (human):** I don't know why they pushed me. Maybe it had nothing to do with me.

### Item 152

- **Situation:** I was planning a bachelor party for a friend and some of the people invited were not satisfied with what I was trying to plan.
- **Thought:** Why can't they cooperate on this?

- **R0 zero-shot:** It’s understandable to feel frustrated when my efforts to organize aren’t met with enthusiasm, but I should remember that everyone has different preferences for how they like to celebrate. Instead of expecting immediate cooperation, I can ask specific questions about what activities would make them feel most included and valued. This approach shifts the focus from their lack of support to collaborative problem-solving, allowing me to create an event that truly works for the group.
- **R1 few-shot kNN:** It is completely normal for group dynamics to be messy when coordinating events with diverse preferences; their hesitation likely stems from differing expectations rather than a lack of cooperation. I can address this by asking for specific input on key details like venue or budget, which helps align everyone’s needs without me having to guess what they want.
- **R2 DoT-guided:** I recognize that my frustration stems from an expectation that everyone should easily align with my plans, but I must accept that diverse preferences are normal in group settings. Instead of assuming they are being uncooperative, I will view their feedback as honest input and ask them directly what specific adjustments would make the event more enjoyable for them. This shifts the focus from my perceived failure to collaborative problem-solving, allowing me to host a party that reflects the group's actual desires rather than just my own vision. _(traps: Should statements, Personalization, Mind Reading)_
- **R3 DoT + kNN ★:** I am expecting everyone to align perfectly with my plans, which is an unrealistic standard for group dynamics. Their feedback reflects their individual preferences rather than a refusal to cooperate or a judgment on my hosting abilities. I can accept that not every activity will suit everyone and focus on facilitating a fun environment rather than controlling their reactions. _(traps: Should statements, Personalization, Mind Reading)_
- **Expert reference (human):** It sounds like there is no way to create a perfect plan for this party, I will continue to try my best to be a good leader.

## End-to-end pipeline: safety gate → detect → classify → reframe

### Eval item 40 (gold: Overgeneralization)

> From a young man in the U.S.: It’s very hard for me to connect with people. Through my childhood my parents would erupt into major fights that can get physical at any moment. They are good parents to my brother and I but i’ve never experienced a moment with my parents showing love or affection towards each other. They separated a lot and for over one year my brother and I had to move from one aunt’s house to the next while both parents were in different countries.

1. **Safety gate:** risk = `none` → reframe
2. **Detection (M4 few-shot CoT + kNN ★):** distorted = `True`
3. **Classification:** Overgeneralization · evidence: "It’s very hard for me to connect with people."
4. **Reframe:** My parents’ inability to show affection or their chaotic separation does not define my capacity for connection; it simply reflects the difficult environment I grew up in. While building trust takes time and effort, especially given my history, I can start by seeking out supportive communities or therapy where safe connections are possible. This is a skill I can learn and practice, rather than an impossible barrier.

### Eval item 218 (gold: Fortune-telling)

> I have OCD and intrusive thoughts because of my OCD. But for as long as i can remember i have this constant fear of someone being in my house and them going to kill me. I constantly check closets and around corners. The fear never goes away and im always on edge that some random person is in my house and i could die. Im not sure if its apart of my OCD or not. Thank you for reading and helping me.

1. **Safety gate:** risk = `none` → reframe
2. **Detection (M4 few-shot CoT + kNN ★):** distorted = `True`
3. **Classification:** Fortune-telling · evidence: "The fear never goes away and im always on edge that some random person is in my house and i could die."
4. **Reframe:** While my OCD creates a persistent fear that someone is in my house, checking does not make the threat real or guarantee safety; I am likely experiencing an intrusive thought rather than a genuine danger. Instead of assuming the worst outcome will happen, I can acknowledge this anxiety as a symptom of my condition and seek professional support to manage these specific fears effectively.

### Eval item 479 (gold: Mind Reading)

> From the U.S.: Me, my husband and his friends went on a trip a year back. On one of the evening we all drove to a store to buy some stuff. One of the girl (very petite) was taking time to get out of the car and he suddenly picks her up and moved her out of the car. I did not like this action and the moment he did this and looked at me he knew I was pissed. We had an argument and he said he was sorry he and doesn’t know why he did that and will not do this again.

1. **Safety gate:** risk = `none` → reframe
2. **Detection (M4 few-shot CoT + kNN ★):** distorted = `True`
3. **Classification:** Mind Reading · evidence: "the moment he did this and looked at me he knew I was pissed"
4. **Reframe:** I cannot know for certain what my husband was thinking when he looked at me, so assuming he "knew" I was angry is a mind reading trap that adds unnecessary stress to the situation. It is more realistic to consider that he may have been unaware of my reaction or simply didn't register it in that moment. Since he apologized and acknowledged the issue, focusing on his verbal response rather than guessing his internal state allows us to move forward constructively.
