---
paths:
  - "frontend/**"
---

# Screens follow docs/design

`docs/design/` is the visual reference for the web UI. Its `README.md` lists every screen, the issue it belongs to and the adaptations of the base design.

- Build each screen from its mockup in `docs/design/screens/`: the HTML for structure and words, the PNG for how it looks.
- Take colours, font sizes, spacing, radius, control heights and layout widths only from `docs/design/tokens.css`. Copy it into the frontend as is and use its custom properties; write no other literal values for these.
- Build components as `docs/design/components.css` does, on the same tokens.
- Where a screen or state has no mockup, follow the nearest one, such as the same kind of card, list or caveat box, instead of inventing a style. Say in the pull request which mockup you followed.
- Show only data the run API serves, or what the README's table "Data the screens need that the API does not have yet" lists. The drawn game pieces in the mockups stand for images from the API.
- When a screen must differ from its mockup, change the mockup and its PNG in the same pull request.
