# Checkout Process: Saga and Failure Model

The buy process spans several services. This page describes how their work is coordinated at runtime, and how failures are handled.

## Coordination Style

Coordination is **purely event-based**. There is no orchestrator component, and no service drives the process centrally. Each participant subscribes to the event that concludes the preceding step, performs a local transaction, and publishes the outcome as a new event. The events are exchanged via _dapr_ pub/sub as described in the [component diagram](component-diagram.md).

The saga is **essentially linear**. The steps form a chain rather than a graph, and no step waits for several predecessors to complete. Only two events have more than one subscriber, and in both cases the additional subscriber performs work that the rest of the chain does not depend on.

## Buy Saga

| Step | Triggered by                                                    | Service   | Action                                                             | Publishes                                                                                                                                                                                                                                                                                                |
| ---- | --------------------------------------------------------------- | --------- | ------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1    | Order is placed                                                 | Order     | Records the order with status `PLACED`                             | [order/order/created](services/order.md#orderordercreated)                                                                                                                                                                                                                          |
| 2    | `order/order/created`                                           | Inventory | Reserves the `ProductItems` for the order                          | [inventory/product-item/reservation-succeeded](services/inventory.md#inventoryproduct-itemreservation-succeeded) or [reservation-failed](services/inventory.md#inventoryproduct-itemreservation-failed)                                                        |
| 3    | `inventory/product-item/reservation-succeeded`                  | Discount  | Validates the order to check if the discounts can still be applied | [discount/order/validation-succeeded](services/discount.md#discountordervalidation-succeeded) or [validation-failed](services/discount.md#discountordervalidation-failed)                                                                                      |
| 4    | `discount/order/validation-succeeded`                           | Payment   | Starts the payment process                                         | [payment/payment/payment-enabled](services/payment.md#paymentpaymentpayment-enabled), then [payment-processed](services/payment.md#paymentpaymentpayment-processed) or [payment-failed](services/payment.md#paymentpaymentpayment-failed) |
| 5    | `payment/payment/payment-enabled`                               | Shipment  | Creates the shipments for the order                                | [shipment/shipment/created](services/shipment.md#shipmentshipmentcreated) or [creation-failed](services/shipment.md#shipmentshipmentcreation-failed)                                                                                                           |
| 6    | `shipment/shipment/created`, `shipment/shipment/status-updated` | Inventory | Updates the inventory status based on the shipment status          | --                                                                                                                                                                                                                                                                                                       |

Two steps have a second subscriber alongside the one that continues the chain:

- On `discount/order/validation-succeeded`, the **Invoice** service creates the invoice and publishes [invoice/invoice/created](services/invoice.md#invoiceinvoicecreated).
- On `payment/payment/payment-enabled`, the **Inventory** service sends the reserved inventory to fulfillment.

The **ShoppingCart** service also subscribes to `order/order/created` to remove the ordered items from the cart, and the **Return** service imports the `Order` and later the `Shipment` so that returns can reference them. Neither is part of the buy saga itself.

## Failure Model

The saga distinguishes two classes of error.

### Transient errors

Errors that are expected to resolve on their own are handled by retrying. Most processes retry indefinitely. The underlying assumption is that a service which is temporarily unavailable becomes available again after some time, so the step eventually succeeds without intervention. Transient errors are therefore not represented as events, and they do not abort the saga.

### Final failures

Errors that will not resolve by retrying are communicated explicitly, as a dedicated event. There is no central coordinator that detects them or decides what to do: the service that detects the failure publishes the corresponding failure event, and each affected participant reacts by undoing its own local work.

| Detected by | Failure event                       | Reacting service | Compensating action                                                                                                                                 |
| ----------- | ----------------------------------- | ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| Discount    | `discount/order/validation-failed`  | Inventory        | Releases the product items related to the order                                                                                                     |
| Payment     | `payment/payment/payment-failed`    | Inventory        | Releases the product items related to the order                                                                                                     |
| Shipment    | `shipment/shipment/creation-failed` | Order            | Triggers order compensation and publishes [order/order-compensation/created](services/order.md#orderorder-compensationcreated) |

### Consistency

Because each step commits locally and the outcome travels as an event, the participating services are not consistent with each other for the duration of the saga, and in particular while a compensation is still propagating. This is an accepted consequence of the loosely coupled, event-based coordination chosen in [ADR-6](adr/6-check-entity-consistency.md) and [ADR-7](adr/7-saga-and-retry-policy.md).
