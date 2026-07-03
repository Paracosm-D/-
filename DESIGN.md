# Design System - 投放素材反馈闭环系统

## Product Context

- **What this is:** 内部 AIGC 投放素材反馈闭环工具，用来把素材生成策略、上线前预测、真实投放结果和误差分析连成一套可复用系统。
- **Who it's for:** AIGC 素材制作人、投放运营、负责复盘素材效果的人。
- **Space/industry:** 移动游戏/应用投放素材生产、创意分析、内部运营效率工具。
- **Project type:** Internal tool, CLI-first workflow, Markdown/CSV/static HTML reports.

## Aesthetic Direction

- **Direction:** Pixel Macaron Barbie.
- **Decoration level:** Expressive but structured.
- **Mood:** 黑色舞台、白色圆角包装卡、粉色像素点阵标题、马卡龙糖果色状态标签。像高级玩具包装和像素设计杂志的结合，但底层仍是投放判断控制台。
- **Reference sites:** Motion, VidMob, Pencil, Replai were used as category references. The shared pattern is creative + metric + recommendation in one view.

## Design Principles

1. **Cute shell, serious core.** 外观可以像素马卡龙，但排序、评分、风险解释必须保持高可读。
2. **Pixel title as identity.** 大标题使用粉色像素/点阵效果，形成明确记忆点。
3. **White packaging panels.** 主要内容放在白色大圆角容器里，黑色背景提供舞台感。
4. **Macaron semantics.** 状态色使用粉、薄荷、奶黄、薰衣草、莓红，但每个颜色仍然有固定语义。
5. **Report is handoff.** 输出物要能直接交给投放团队，不依赖口头说明。

## Typography

- **Display / Pixel Title:** Pixelify Sans or DotGothic16. Used for hero titles and special report headers.
- **Script Accent:** Pacifico or a similar soft script. Used sparingly for small decorative words like "Duo".
- **Body:** Source Sans 3. Used for paragraphs, labels, table headers, report text.
- **Chinese fallback:** Noto Sans SC.
- **UI / Labels:** Source Sans 3, 600 weight for labels and table headers.
- **Data / Tables:** JetBrains Mono with tabular numbers. Used for scores, IDs, CTR/CVR/CPI, file hashes, batch IDs.
- **Code / CLI:** JetBrains Mono.
- **Loading:** Prefer self-hosted fonts for the product. For previews, Google Fonts or Bunny Fonts are acceptable.

### Type Scale

- Page title: 42px / 48px, weight 700, pixel title only.
- Section title: 18px / 26px, weight 700.
- Card title: 15px / 22px, weight 700.
- Body: 14px / 22px, weight 400.
- Table: 13px / 20px, weight 400.
- Label: 12px / 16px, weight 600.
- Micro / metadata: 11px / 14px, weight 500.

## Color

- **Approach:** Pixel macaron palette + semantic state color.
- **Mood:** 像素马卡龙芭比色系。黑色外场、奶白主面板、棉花糖粉主色、薄荷绿成功、奶油黄观察、薰衣草信息、莓红风险。
- **Primary:** `#FF9ED8` - cotton candy pink for hero title, main action, selected state.
- **Secondary:** `#B8A7FF` - lavender for informational state, links, report references.
- **Accent:** `#FFE38A` - custard yellow for observation, pending confirmation, medium risk.
- **Background:** `#050505` - black stage.
- **Surface:** `#FFFDF9` - milk white card.
- **Surface Alt:** `#FFF1F8` - blush panel.
- **Border:** `#111111` - black package outline.
- **Text:** `#171217` - soft black.
- **Muted Text:** `#6F6270`.
- **Subtle Text:** `#B8A9B8`.

### Semantic Colors

- **Success:** `#8EECCB` - priority投放, prediction hit, confirmed.
- **Warning:** `#FFE38A` - 观察投放, needs review, medium risk.
- **Error:** `#FF5F93` - 高风险, 暂不投放, prediction miss.
- **Info:** `#B8A7FF` - neutral insight, metadata, links.

### Dark Mode

This system is dark-stage by default. Do not add a separate dark mode for MVP.

## Spacing

- **Base unit:** 8px.
- **Density:** Compact inside playful shells.
- **Scale:** 2xs 2px, xs 4px, sm 8px, md 16px, lg 24px, xl 32px, 2xl 48px, 3xl 64px.
- **Table row height:** 36-44px.
- **Card padding:** 12-16px.
- **Page section gap:** 24px.
- **Report max width:** 1280px for HTML, full width for CSV/Markdown tables.

## Layout

- **Approach:** Grid-disciplined content inside packaging-like white panels.
- **Primary layout:** Oversized pixel hero panel, then metric pills, dense leaderboard, asset detail cards, calibration insights.
- **Grid:** 12 columns on desktop, single column on narrow screens.
- **Max content width:** 1440px for app-like HTML reports.
- **Border radius:** sm 6px, md 10px, lg 24px, shell 34px, full 9999px.
- **Cards:** Use only for repeated asset cards, summaries, and warnings. Do not nest cards inside cards.
- **Tables:** Tables are the primary UI. Use sticky headers if implemented in HTML.

## Components

### Leaderboard Table

Required columns:

`排名 | 素材ID | 推荐等级 | 综合评分 | 钩子分 | CTR预估 | CVR预估 | 风险分 | 推荐投放场景 | 文件路径`

Rules:

- Default sort by final score descending.
- High risk rows use error color and left border.
- Scores use tabular numbers.
- Recommendation tier must be visually scannable before reading the full row.

### Asset Card

Required sections:

1. Header: asset id, recommendation tier, final score, confidence.
2. Rewrite focus: confirmed tags.
3. Strengths: why this may work.
4. Risks: why this may fail.
5. Suggested投放场景.
6. File links: video, prompt, storyboard.

### Review Sheet

Required fields:

`素材ID | 自动抽取标签 | 证据文本片段 | 确认标签 | 备注 | 状态`

Rules:

- Unreviewed rows should be visually distinct.
- Confirmed rows should recede.
- Evidence text should be clipped by default with an expanded view in HTML.

### Calibration Report

Required buckets:

- Prediction hit: high score + high actual.
- Misjudged: high score + low actual.
- Missed winner: low score + high actual.
- Correct filter: low score + low actual.

The report must end with next-batch generation guidance, not just analysis.

## Motion

- **Approach:** Minimal-functional with playful hover polish.
- **Duration:** micro 50-100ms, short 150-250ms, medium 250-400ms.
- **Easing:** enter ease-out, exit ease-in, move ease-in-out.
- **Allowed:** hover highlights, row expansion, filter transitions, loading progress.
- **Avoid:** scroll choreography, decorative motion, animated gradients.

## Accessibility

- Text contrast should meet WCAG AA where feasible.
- Do not rely on color alone for recommendation tiers. Include text labels.
- Table cells must preserve readable line height.
- HTML reports should support keyboard focus for expandable rows or cards.

## Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-07-03 | Use Industrial / Utilitarian design direction | Superseded by Pixel Macaron Barbie direction after user requested a more playful visual identity. |
| 2026-07-03 | Use table-first layout | The core workflow is ranking, review, and handoff. Tables carry that better than gallery-first UI. |
| 2026-07-03 | Use restrained semantic color | Risk, confirmation, and recommendation tiers need clear visual meaning. |
| 2026-07-03 | Keep motion minimal-functional | This is a report/control surface. Motion should reduce uncertainty, not add personality. |
| 2026-07-03 | Switch to Pixel Macaron Barbie color system | User requested the visual style shown in the reference image: black stage, white rounded panel, pink pixel typography, macaron palette. |
