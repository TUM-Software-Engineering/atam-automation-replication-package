# Source of the case study documentation

The case study is MiSArch, a microservice-based e-commerce reference architecture. Its documentation, which the study uses, was revised for the study in a fork of the original documentation.

## Original documentation

- Repository: <https://github.com/MiSArch/docs>, website: <https://misarch.github.io/docs>
- License: MIT (see `LICENSE` in the original repository)
- Version: commit `0d45cc63e1` of 2 March 2026, the latest commit of the original. The fork is based on this commit.

## Revised documentation

The revised documentation is a fork of the original repository:

- Repository: <https://github.com/qw3ry/misarch-docs>, website: <https://qw3ry.github.io/misarch-docs>
- Version: commit `b205e5d5f8` of 27 September 2026, the last commit before the expert survey started. Both forms of the documentation in this folder were generated from this commit.

The revision kept the system and its existing decisions but restructured and extended their documentation, so that the requirements, the quality goals, and the decisions are documented explicitly:

- **Scope.** Pages that do not describe the system were removed: installation and user manuals, the documentation of the other repositories, Kubernetes and tooling guides, the experiment configuration, and the GraphQL API reference. The remaining pages were simplified and reordered into `requirements/` and `architecture/`.
- **Requirements.** The original requirements page was replaced by domain requirements (`domain-requirements.md`) and detailed non-functional requirements (`non-functional-requirements.md`), including requirements for parts of the architecture that the original did not cover. The user journeys became use cases (`use-cases.md`) with flowcharts, and the business processes moved to the requirements and got BPMN sources.
- **Quality attribute scenarios.** `requirements/atam-scenarios.md` is new. It contains the quality attribute scenarios that the study uses.
- **Architecture decisions.** The ADRs were renumbered and reworked into a consistent format:

  | ADR in the study                                                | Origin   |
  |-----------------------------------------------------------------|----------|
  | ADR-1 Use monolithic frontend                                   | ADR 0000 |
  | ADR-2 Use GraphQL API gateway                                   | ADR 0001 |
  | ADR-3 Merge category and product service                        | ADR 0003 |
  | ADR-4 Service-owned databases and per-service technology stacks | new      |
  | ADR-5 Pagination                                                | ADR 0007 |
  | ADR-6 Check entity consistency                                  | ADR 0009 |
  | ADR-7 Checkout process coordination and retry handling          | new      |
  | ADR-8 Use Dapr for inter-service communication                  | new      |
  | ADR-9 Authentication at the gateway                             | new      |

  The original ADRs 0002 (GraphQL federation), 0004 (no category hierarchy), 0005 (ID spelling), 0006 (GraphQL documentation), 0008 (story points), and 0010 (health endpoint) were removed. The study evaluates ADR-2, ADR-4, ADR-6, ADR-7, and ADR-8.
- **Services and diagrams.** The service pages were simplified and the GraphQL-specific parts removed. The component and domain diagrams were updated to the current Hylimo version and partly redrawn; diagram sources are kept as Hylimo, Mermaid, and BPMN files.
- **Agent guidance.** `AGENTS.md` describes the layout of the documentation for LLM agents. It is not part of the published website.

## The two forms in this folder

- `expert-view/`: the static website that the experts used, built with Docusaurus 3.10.2 from the fork.
- `agent-input/`: the documentation as given to the agents, a Markdown export of the same commit. The export
  - removes the front matter and the MDX imports,
  - replaces the rendered diagrams with links to their sources in `diagrams/`,
  - turns admonitions (info, warning boxes) into block quotes and expands the collapsible sections,
  - rewrites links to relative `.md` paths and adds an index page (`README.md`) to `requirements/`, `architecture/`, `architecture/adr/`, and `architecture/services/`, and a heading to `overview.md`.

  Apart from this formatting, the text is identical to the fork.
