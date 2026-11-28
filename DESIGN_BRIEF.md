# Al-ʿIlm conversation design brief

Redesign the actual Streamlit entry point around one persistent conversation. The supplied landscape iPad screenshot is the baseline. At that size, the old project rail, open conversation manager and model installer push writing below the fold.

## Composition

Give the first screen a compact identity bar, one short invitation and one rounded message composer. Keep the text measure within 780 CSS pixels. Use system typography, neutral light and dark surfaces, a clear focus ring and at least 44 CSS pixels for the primary touch controls. Respect safe-area insets. Allow the Streamlit host to retain its own controls. Measure the composer in the outer page because passing a test inside a tall embedded frame can still leave the user scrolling.

## Interaction contract

- The plus beside the draft opens a labelled tool picker. Work, source research, attachments and past papers share this entry point. Opening a tool keeps the conversation present. Closing it restores focus to the composer and preserves the draft.
- Work starts from the current draft and can return its result to the originating transcript. Let a student bring an indexed question and its source identifier back into chat without revealing the mark scheme.
- Put search, project switching and thread management behind History. Put reasoning, skills and opt-in context controls in Chat options. A fresh visitor can type before downloading weights. Ask before initiating the starter download and preserve the unsent prompt.
- Use native modal dismissal and accessible control names. Keep the writing field reachable in portrait and landscape. Keep existing document, research and study workflows usable with touch and keyboard.
- Preserve the £0 default, existing personal projects and the distinction between browser and personal-host capabilities. Communicate a missing model or service honestly.

## Acceptance

Check portrait and landscape composition in both colour schemes, draft retention through a tool, Escape dismissal, project isolation, stored conversation recovery, an actual model response and a real file download. Report the browser engine and distinguish emulation from a physical iPad. Use the deployed entry point locally for integration checks. Verify the published GitHub revision independently from the hosted rollout.

The interaction reference is OpenAI’s documented composer access for [deep research](https://help.openai.com/en/articles/10500283-deep-research-faq) and [study mode](https://help.openai.com/en/articles/11780217-chatgpt-study-mode-faq).

![Dark landscape workspace captured from Streamlit at 1024 by 620 CSS pixels](docs/conversation-ipad.png)
