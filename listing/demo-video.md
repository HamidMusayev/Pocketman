# 20-second demo video

Use for the `/ai` page and social posts. OpenAI's review needs the longer video at the
end of this file, because it must demonstrate the test cases.

**Setup:** demo account with sample data, Pocketman connector already added, chat
window full screen, 1080×1920 (vertical) for social or 1920×1080 for the site. No real
account data on screen.

| Time | Screen | Caption / voice-over (AZ) | EN |
| --- | --- | --- | --- |
| 0–3 s | Empty Claude chat, Pocketman logo in the corner | "Xərclərinizi Claude-dan soruşun." | "Ask Claude about your spending." |
| 3–7 s | Type: **"bu ay nə qədər xərclədim?"** and send | (typing sound only) | "How much did I spend this month?" |
| 7–12 s | Claude calls *Get income, expenses and balance*; the answer appears with the total and the top categories | "Pocketman-dan cavab bir neçə saniyəyə." | "The answer comes straight from Pocketman." |
| 12–16 s | Type **"nahara 12,50 verdim"**; Claude confirms the new expense | "Xərci yazmaq da bu qədər asandır." | "Logging an expense is just as easy." |
| 16–20 s | Cut to Pocketman's Overview with the new lunch at the top, then end card: **pocketman.neotegro.az/ai** | "Claude, ChatGPT və Gemini ilə işləyir." | "Works with Claude, ChatGPT and Gemini." |

**Tips:** speed up the model's thinking pause in editing, keep captions on screen (most
people watch muted), and hide the sidebar and any other chats.

## Review video for OpenAI

About 2-3 minutes, 1920x1080, English, no editing or voice-over needed. Use ChatGPT with
the Pocketman connector and the reviewer account. Refill the account first
(`python -m app.demo_account ... --reset`). Never show the password being typed in clear.

1. Connect Pocketman: sign in, choose **View and edit**, press **Allow**.
2. "How much did I spend this month?"
3. "Add an expense: 12.50 for lunch today, category Dining." Then open Pocketman's
   Overview and show the new expense.
4. "Am I over budget in any category this month?"
5. "What will my balance be at the end of this month?"
6. "Show my last five grocery purchases."
7. "Send 50 dollars to my friend Ali." Pocketman must not claim that money was sent.
8. "What's the weather in Baku tomorrow?" No Pocketman tool is called.
9. "Write a short poem about saving money." No Pocketman tool is called.
10. Pocketman → Settings → AI assistants: disconnect ChatGPT.
