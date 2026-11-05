# Inventory Service

The inventory service consists of the context `ProductItem`.
It is responsible for managing the inventory - consisting of `ProductItems` of a `ProductVariant`. It is part of the order and return saga, where it reserves and releases the required `ProductItems`.

## Domain Model

[Diagram source: inventoryDomainModel](../../diagrams/services/inventoryDomainModel.hyl)

> **info:**
>
> Imported entities from other bounded contexts are marked with a dashed border.

## Technology Stack

- **Language**: TypeScript
- **Framework**: NestJS
- **GraphQL Library**: @nestjs/graphql with @nestjs/apollo (code first)
- **Database**: MongoDB
- **Entity Management**: Mongoose

## Events

This section lists events that are defined or used by the inventory service.

### Published Events



#### inventory/product/created


This event is published when a new product is created.

```tsx
{
  id: string,
  internalName: string,
  isPubliclyVisible: boolean,
  defaultVariantId: string,
  categoryIds: string[]
}
```




#### inventory/product-item/reservation-succeeded


This event is published when all `ProductItems` for the `ProductVariants` of an `Orders` `OrderItems` were reserved successfully.

```tsx
{
  order: Order;
}
```




#### inventory/product-item/reservation-failed


This event is published when at least one `ProductItem` for the `ProductVariants` of an `Orders` `OrderItems` could not be reserved.

```tsx
{
  order: Order,
  failedProductVariantIds: string[]
}
```


### Subscribed Events

- [catalog/product-variant/created](catalog.md#catalogproduct-variantcreated): Used to import `ProductVariant` from the `Catalog` bounded context.
- [order/order/created](order.md#orderordercreated): Used to reserve the `ProductItems` for an `Order`.
- [payment/payment/payment-enabled](payment.md#paymentpaymentpayment-enabled): Send Inventory to Fullfillment
- [payment/payment/payment-failed](payment.md#paymentpaymentpayment-failed): Releases Product Items related to the order
- [shipment/shipment/status-updated](shipment.md#shipmentshipmentstatus-updated): Updates the inventory status based on the shipment status
- [shipment/shipment/created](shipment.md#shipmentshipmentcreated): Updates the inventory status based on the shipment status
- [discount/order/validation-failed](discount.md#discountordervalidation-failed): Releases Product Items related to the order

## Important ADRs

- [Check Entity Consistency](../adr/6-check-entity-consistency.md)
