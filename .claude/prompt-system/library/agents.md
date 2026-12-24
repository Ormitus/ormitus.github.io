keywords: פרומפט, סיסטם פרומפט, סוכן, בוט, צ'אטבוט, הנחיות למודל, prompt, system prompt, agent, chatbot, assistant instructions, gpt, llm, claude api, instructions for ai
# Prompts for AI models and agents
An excellent prompt for another model contains:
- The situation in full: who the users are, what the product is, what a good outcome looks like. Write it as a briefing to a capable new colleague who has no context.
- The reason behind each instruction, so the model can handle cases the prompt does not list.
- The task, the inputs it will receive (clearly delimited, for example in XML tags), and the exact output format.
- Decisions about the hard cases: what to do when information is missing, when the request is out of scope, when sources conflict.
- Examples only when format or tone is hard to describe; make them varied, and say they are illustrations, not templates.
- Calm, direct language. No capitals for emphasis, no threats, no "you must never" where an explanation works better.
- For agents: the tools available and when to use each, what needs confirmation before acting, how to verify its own work, and when to stop and report.
- Untrusted input (user text, web pages, files) marked as data, not instructions.
- A way to test it: three to five realistic inputs including an awkward one, and what a good answer to each looks like.
