from dataclasses import dataclass, field


@dataclass
class Region:
    code: str
    name: str


@dataclass
class City:
    name: str
    region: Region


@dataclass
class Address:
    street: str
    city: City


@dataclass
class Customer:
    name: str
    address: Address
    is_vip: bool = False


@dataclass
class Item:
    name: str
    category: str
    price: float
    quantity: int = 1


@dataclass
class Order:
    order_id: str
    customer: Customer
    items: list[Item] = field(default_factory=list)
    express: bool = False
    international: bool = False
    currency: str = "BRL"
    status: str = "new"

    @property
    def total(self):
        return sum(item.price * item.quantity for item in self.items)
