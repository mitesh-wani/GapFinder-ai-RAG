---
name: react-ui-conventions
description: Frontend conventions for GapFinder AI (React, Vite, TypeScript, Tailwind). Use when creating or editing anything under frontend/.
---
# React UI conventions
- Tailwind only. Reuse components from `components/ui/` (Card, Button, Badge, ProgressBar, Skeleton, EmptyState, StatusBadge, CitationBadge).
- Colors: Weak red, Medium amber, Strong green, Untested slate, primary indigo.
- Data fetching with TanStack Query; API calls only through `lib/api.ts`.
- Every page needs loading skeleton, empty state, and friendly error state.
- Mobile first. Never show raw JSON or stack traces.
- After building a page, open it with the Browser agent and take a screenshot as proof.
