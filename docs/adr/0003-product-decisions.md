# ADR 0003: Product decisions for the MVP

Date: 2026-12-10 · Status: accepted

| Decision | Choice |
| --- | --- |
| Unreviewed reports | Public immediately with an "Unreviewed" evidence label; auto-held if a privacy screen trips or the category is sensitive |
| Languages | English only; every string goes through i18n files so more languages need no refactor |
| AI | None in the MVP; a provider-agnostic suggestions interface is reserved for later |
| Demo geography | A fictional neighbourhood ("Echo Nagar") over central Nagpur |
| Map | MapLibre GL with OpenFreeMap tiles; provider configurable |
