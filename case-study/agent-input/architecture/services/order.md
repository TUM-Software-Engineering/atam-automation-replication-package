# Order Service

The order service provides the bounded context `Order`.
It is responsible for managing orders of users.

## Domain Model

[Diagram source: orderDomainModel](../../diagrams/services/orderDomainModel.hyl)

> **info:**
>
> Imported entities from other bounded contexts are marked with a dashed border.

## Technology Stack

- **Language**: Rust
- **Framework**: [axum](https://docs.rs/axum/latest/axum/)
- **GraphQL Library**: [async_graphql](https://docs.rs/async-graphql/latest/async_graphql/)
- **Database**: MongoDB

## Events

This section lists events that are defined or used by the order service.

### Published Events


    
#### order/order/created
    

This event is published when an order is placed, which means its order status is set to `PLACED`.

```tsx
{
  id: string;
  userId: string;
  createdAt: string;
  orderStatus: OrderStatus;
  placedAt: string;
  rejectionReason?: RejectionReason;
  orderItems: OrderItem[];
  shipmentAddressId: string;
  invoiceAddressId: string;
  compensatableOrderAmount: number;
  paymentInformationId: string;
  paymentAuthorization?: PaymentAuthorization;
  vatNumber?: string;
}
```


    
#### order/order-compensation/created
    

This event is published when an order should be compensated due to a failed shipment.

```tsx
{
  id: string,
  orderId: string,
  orderItemIds: string[],
  triggeredAt: DateTime,
  amountToCompensate: number
}
```


### Subscribed Events

- [catalog/product-variant-version/created](catalog.md#catalogproduct-variant-versioncreated): Used to obtain the current product variant versions for product variants.
- [discount/coupon/created](discount.md#discountcouponcreated): Used to validate the existence of coupons.
- [tax/tax-rate-version/created](tax.md#taxtax-rate-versioncreated): Used to obtain the current tax rate versions for tax rates.
- [shipment/shipment-method/created](shipment.md#shipmentshipment-methodcreated): Used to validate the existence of shipment methods.
- [user/user/created](user.md#userusercreated): Used to validate that orders belong to an existing user.
- [address/user-address/created](address.md#addressuser-addresscreated): Used to validate that addresses exist for a user.
- [address/user-address/archived](address.md#addressuser-addresscreated): Used to validate that addresses exist for a user.
- [shipment/shipment/creation-failed](shipment.md#shipmentshipmentcreation-failed): Used to trigger order compensation for a shipment.
