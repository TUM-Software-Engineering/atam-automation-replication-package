# Component Diagram

Overview of the main components and their interactions in the Misarch architecture.

In addition, each service has an associated database. These are omitted in the overview picture. The communication between the components works via dapr and event buses, detailed below the component diagram. A **dottet line** denotes synchronous communication, a **solid line** asynchronous communication

[Diagram source: component](../diagrams/component.hyl)

## Communication Between Service Components

The service components communicate via _dapr_. The **synchronous communication** (dottet line, dapr service invocation) and **asynchronous communication** (solid line, dapr pub/sub via event bus) works as follows:

[Diagram source: componentInteraction](../diagrams/componentInteraction.hyl)
