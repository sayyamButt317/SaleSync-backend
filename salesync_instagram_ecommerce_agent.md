# Salesync — Instagram E-commerce Sales Agent

## 1. Overview

The Instagram E-commerce Sales Agent is an AI sales employee designed for businesses that sell products through Instagram DMs.

The first target niche should be **fashion / clothing e-commerce**, because Instagram is naturally product-discovery driven and customers frequently ask questions about products, sizes, prices, availability, delivery, and ordering directly inside DMs.

### Core positioning

> **Turn Instagram DMs into an automated sales channel.**

The agent should not behave like a generic chatbot. It should access the business's actual product data and execute sales workflows.

---

# 2. Primary Customer Journey

```text
Instagram Customer
        ↓
      DM
        ↓
Instagram Webhook
        ↓
Salesync
        ↓
Identify Business / Instagram Account
        ↓
Load Customer Conversation
        ↓
Instagram Sales Agent
        ↓
Understand Intent
        ↓
Product Search / Recommendation
        ↓
Price + Availability
        ↓
Product Selection
        ↓
Order Capture
        ↓
Customer Details
        ↓
Create Order
        ↓
Confirmation
        ↓
Follow-up / Human Handoff
```

---

# 3. Example Conversation

### Product discovery

**Customer**

> How much is this dress?

**Agent**

> This dress is PKR 5,500. We currently have S, M and L available. What size would you like?

---

### Product recommendation

**Customer**

> I need something for a wedding.

**Agent**

> Absolutely. I can help with that. Are you looking for something more elegant and minimal, or something more heavily embellished?

The agent should use the customer's answers to recommend products from the actual catalog.

---

### Product selection

**Customer**

> Show me something in black under 8k.

**Agent**

> Here are a few options under PKR 8,000:
>
> 1. Black Satin Dress — PKR 6,500
> 2. Noir Evening Dress — PKR 7,200
> 3. Classic Black Maxi — PKR 7,800
>
> Which one would you like to see?

---

### Stock checking

**Customer**

> Is number 2 available in medium?

**Agent**

> Yes, the Noir Evening Dress is available in Medium.

---

### Order intent

**Customer**

> I want it.

**Agent**

> Great. I can help place the order. Please share your name and delivery city.

---

### Order capture

The agent collects:

```text
Customer Name
Phone Number
Product
Variant
Size
Quantity
City
Delivery Address
Payment Method
```

Then creates an order through the business's order system.

---

# 4. MVP Features

## 4.1 Product Catalog Lookup

The agent must be able to retrieve:

- Product name
- Product description
- Price
- Sale price
- Category
- Sizes
- Colors
- Variants
- Stock status
- Images
- SKU
- Product URL
- Material
- Brand
- Tags

Example:

```json
{
  "product_id": "prod_123",
  "name": "Noir Evening Dress",
  "category": "Dresses",
  "price": 7200,
  "currency": "PKR",
  "sizes": ["S", "M", "L"],
  "colors": ["Black"],
  "stock": {
    "S": 3,
    "M": 7,
    "L": 2
  },
  "status": "active"
}
```

The agent must never invent product information.

---

# 5. Product Search

Customers should be able to search naturally.

Examples:

```text
Show me black dresses
I need something under 10k
Do you have summer outfits?
Show me something for a wedding
What do you have in medium?
I need a casual outfit
Do you have this in large?
```

The agent converts natural-language requests into structured search criteria.

Example:

```text
User:
"Show me black dresses under 8000"

↓

category = dresses
color = black
max_price = 8000
```

Then query the business catalog.

---

# 6. Product Recommendation Engine

The agent should recommend products based on customer requirements.

Inputs can include:

```text
Category
Budget
Color
Size
Occasion
Style
Gender
Material
Preference
Previous selections
```

Example:

```text
Customer:
"I need something elegant for a wedding, around 10k."

Agent:
→ category = dress
→ occasion = wedding
→ style = elegant
→ budget <= 10,000

→ search catalog

→ rank products

→ recommend top 3
```

Recommendations must be based on actual inventory.

---

# 7. Product Details

When a customer asks for details, the agent should provide:

- Product name
- Price
- Available sizes
- Available colors
- Material
- Description
- Stock
- Delivery information
- Product images where supported
- Product page URL where available

Example:

```text
Customer:
"What material is this?"

Agent:
"It's made from premium satin. It's currently available in S, M and L."
```

---

# 8. Price Handling

The agent can answer:

```text
How much is this?
What's the price?
Is this on sale?
Do you have anything cheaper?
What do you have under 5k?
```

The price must always come from the business catalog.

The agent must not:

- Invent discounts
- Invent prices
- Offer unauthorized discounts
- Change product prices
- Promise promotions that do not exist

---

# 9. Inventory / Stock Checking

The agent should check live inventory before confirming availability.

Examples:

```text
Do you have Medium?
Is this available?
Do you have black?
How many are left?
```

Recommended tool:

```python
check_product_availability(
    product_id,
    variant_id=None,
    size=None,
    color=None
)
```

The agent should distinguish:

```text
in_stock
low_stock
out_of_stock
unknown
```

---

# 10. Order Capture

Once the customer clearly wants to purchase, the agent starts the order flow.

### Required information

```text
Customer Name
Phone
Product
Variant
Size
Color
Quantity
City
Delivery Address
Payment Method
```

The agent should ask only for missing information.

Example:

```text
Customer:
"I want the black dress in Medium."

Agent:
"Perfect. I have the Black Evening Dress in Medium.
What name should I use for the order?"
```

After receiving the name:

```text
"And what city should we deliver it to?"
```

The agent should not repeatedly ask for information already provided.

---

# 11. Order Creation

Recommended tool:

```python
create_order(
    customer_id,
    items,
    shipping_address,
    payment_method
)
```

Example order:

```json
{
  "customer_id": "customer_123",
  "items": [
    {
      "product_id": "prod_123",
      "variant_id": "variant_m_black",
      "quantity": 1
    }
  ],
  "shipping": {
    "name": "Customer Name",
    "phone": "+923001234567",
    "city": "Lahore",
    "address": "..."
  },
  "payment_method": "cod"
}
```

The agent should only confirm an order after the order system successfully creates it.

---

# 12. Explicit Order Confirmation

Before final order creation, show the customer a summary.

Example:

```text
Here’s your order:

Noir Evening Dress
Size: Medium
Color: Black
Quantity: 1
Price: PKR 7,200
Delivery: Lahore

Would you like me to place the order?
```

Only after explicit confirmation:

```text
Yes
Place it
Confirm
Go ahead
```

should the agent create the order.

---

# 13. Customer Profile

Each Instagram user should have a customer record.

Recommended fields:

```text
customer_id
company_id
instagram_user_id
name
username
phone
email
city
preferences
last_product
last_conversation_at
created_at
updated_at
```

The same customer should be recognized across conversations.

---

# 14. Conversation Memory

The agent should remember relevant conversation context.

Example:

```text
Customer:
Show me dresses under 10k.

Agent:
...

Customer:
Which one is available in medium?

Agent:
The second one is available in Medium.

Customer:
I'll take it.
```

The agent must understand that "it" refers to the previously selected product.

For multi-tenant deployments:

```text
thread_id = company_id + ":" + instagram_user_id
```

Never use only the Instagram user ID as the conversation key.

---

# 15. Lead Qualification

Not every Instagram conversation immediately becomes an order.

The agent can classify users as:

```text
new_lead
interested
high_intent
order_ready
customer
```

Example high-intent signals:

```text
How can I order?
Do you deliver to Lahore?
Can I pay cash on delivery?
Is Medium available?
I want this one.
How soon can I get it?
```

These signals can be used for lead scoring.

---

# 16. Human Handoff

The agent must support human takeover.

Human handoff should happen when:

- Customer explicitly asks for a human
- Customer is angry
- Customer has a complex complaint
- Payment issue occurs
- Refund is requested
- Product information is unavailable
- Order requires manual intervention
- Agent confidence is low

Example:

```text
Customer:
I want to speak with someone.

Agent:
Absolutely. I'll connect you with a member of our team.
```

The conversation should then be marked:

```text
human_handoff = true
```

The assigned team member should be notified.

---

# 17. Agent Mode Switching

Each Instagram conversation should support:

```text
AI Mode
Human Mode
```

### AI Mode

Salesync handles incoming messages automatically.

### Human Mode

Messages are routed to the human team member.

### Hybrid Mode

AI handles normal messages but escalates conversations when required.

This should integrate with the existing Salesync human-handoff architecture.

---

# 18. Follow-ups

The agent should be able to follow up with customers who showed purchase intent but did not complete an order.

Example:

```text
Customer:
I'll think about it.

Agent:
No problem 😊 I'll be here if you need anything.
```

Later:

```text
Hi! Just checking in — are you still interested in the Noir Evening Dress?
```

Follow-up rules must be configurable by the business.

Example:

```json
{
  "enabled": true,
  "delay_hours": 24,
  "max_followups": 2
}
```

The agent should not spam customers.

---

# 19. Abandoned Product Inquiry

Example:

```text
Customer:
Is this available in Medium?

Agent:
Yes, Medium is available.

Customer:
Okay thanks.
```

The system can identify this as an unfinished purchase opportunity.

Possible follow-up:

```text
Hi! The Medium is still available if you'd like us to reserve one for you.
```

---

# 20. Recommended Agent Tools

The agent should operate through tools instead of directly manipulating business data.

### Catalog

```python
search_products()
get_product()
get_product_variants()
check_product_availability()
```

### Customer

```python
get_customer()
create_customer()
update_customer()
```

### Orders

```python
create_order()
get_order()
update_order()
cancel_order()
```

### Sales

```python
calculate_cart()
check_delivery_availability()
get_shipping_options()
```

### Human Support

```python
request_human_handoff()
notify_team_member()
```

---

# 21. Suggested LangGraph Architecture

```text
START
  ↓
Instagram Message Handler
  ↓
Language / Intent Detection
  ↓
Conversation Context
  ↓
Sales Router
  ├── Product Search
  ├── Product Details
  ├── Recommendation
  ├── Availability
  ├── Order Flow
  ├── Order Status
  ├── FAQ
  ├── Complaint
  └── Human Handoff
          ↓
      Tool Execution
          ↓
    Response Generator
          ↓
      Save Message
          ↓
    Send Instagram Reply
          ↓
         END
```

---

# 22. Intent Classification

Recommended initial intents:

```python
class InstagramIntent(str, Enum):
    PRODUCT_SEARCH = "product_search"
    PRODUCT_DETAILS = "product_details"
    PRODUCT_RECOMMENDATION = "product_recommendation"
    PRICE = "price"
    AVAILABILITY = "availability"
    ORDER = "order"
    ORDER_STATUS = "order_status"
    DELIVERY = "delivery"
    PAYMENT = "payment"
    FAQ = "faq"
    COMPLAINT = "complaint"
    HUMAN_HANDOFF = "human_handoff"
    OTHER = "other"
```

---

# 23. State Design

Suggested state:

```python
class InstagramSalesState(TypedDict):
    message: str

    company_id: str
    instagram_user_id: str

    customer_id: NotRequired[str | None]
    customer_name: NotRequired[str | None]

    language: NotRequired[str]

    intent: NotRequired[str | None]

    product_query: NotRequired[str | None]
    selected_product_id: NotRequired[str | None]
    selected_variant_id: NotRequired[str | None]

    size: NotRequired[str | None]
    color: NotRequired[str | None]
    quantity: NotRequired[int | None]

    cart: NotRequired[list[dict]]
    order_id: NotRequired[str | None]

    shipping_city: NotRequired[str | None]
    shipping_address: NotRequired[str | None]
    payment_method: NotRequired[str | None]

    matched_products: NotRequired[list[dict]]

    lead_status: NotRequired[str | None]

    human_handoff: NotRequired[bool]
    response: NotRequired[str | None]

    error: NotRequired[str | None]
```

---

# 24. Multi-Tenant Architecture

Every Instagram account belongs to a Salesync company.

```text
Instagram Account
       ↓
Instagram Business Account ID
       ↓
Salesync Connection
       ↓
company_id
       ↓
Customer
       ↓
Conversation
       ↓
Agent
       ↓
Company Catalog
       ↓
Company Orders
```

Every database query must include tenant isolation.

Example:

```python
search_products(
    company_id=company_id,
    query=query
)
```

Never allow:

```python
search_products(query=query)
```

without tenant context.

---

# 25. Instagram Webhook Flow

```text
Instagram
   ↓
Webhook
   ↓
Extract:
- sender ID
- recipient/business account ID
- message
- message ID
   ↓
Resolve Salesync Connection
   ↓
Resolve company_id
   ↓
Resolve customer
   ↓
Build thread_id
   ↓
Invoke Instagram Agent
   ↓
Execute tools
   ↓
Save conversation
   ↓
Send Instagram response
```

Recommended conversation key:

```python
thread_id = f"{company_id}:{instagram_user_id}"
```

---

# 26. Database Model

Recommended core tables:

```text
companies
instagram_connections
customers
conversations
messages
products
product_variants
inventory
orders
order_items
followups
agent_configs
human_handoffs
```

### Products

```text
id
company_id
name
description
category
price
sale_price
currency
status
sku
images
created_at
updated_at
```

### Product Variants

```text
id
company_id
product_id
size
color
sku
stock_quantity
status
```

### Orders

```text
id
company_id
customer_id
status
total_amount
currency
payment_method
shipping_address
created_at
updated_at
```

---

# 27. Knowledge Base

The agent should support a business knowledge base for information such as:

```text
Shipping policy
Return policy
Exchange policy
Refund policy
Payment methods
Delivery times
Size guide
Store locations
Business hours
Warranty
Promotions
```

Important rule:

> Product data and operational policies should come from authoritative business data, not model memory.

---

# 28. Safety / Business Guardrails

The agent must never:

- Invent products
- Invent stock
- Invent prices
- Invent discounts
- Promise refunds without policy support
- Confirm unavailable inventory
- Create duplicate orders accidentally
- Expose another customer's information
- Access another company's catalog
- Claim an order was created when the API failed

For uncertain situations:

```text
I don't have enough information to confirm that. Let me connect you with our team.
```

---

# 29. Analytics

Salesync should track:

```text
Instagram conversations
New customers
Product inquiries
Products recommended
Products selected
Orders created
Order conversion rate
Human handoffs
Average response time
Abandoned conversations
Follow-up conversion
Revenue attributed to AI
```

Key KPI:

```text
Instagram DM → Order Conversion Rate
```

This makes the agent measurable as a sales employee rather than just a chatbot.

---

# 30. Admin Dashboard

Business users should see:

### Conversations

```text
Customer
Instagram username
Intent
Lead status
Last message
AI / Human mode
```

### Products

```text
Product
Price
Stock
Variants
Status
```

### Orders

```text
Order ID
Customer
Items
Amount
Status
Payment
Created
```

### AI Performance

```text
Conversations handled
Orders generated
Conversion rate
Human handoffs
Revenue
```

---

# 31. Agent Configuration

Business should be able to configure:

```json
{
  "agent_name": "Sales Assistant",
  "tone": "friendly",
  "language": ["en", "ur"],
  "currency": "PKR",
  "order_enabled": true,
  "recommendations_enabled": true,
  "followups_enabled": true,
  "human_handoff_enabled": true,
  "cod_enabled": true
}
```

Additional configurable settings:

```text
Brand voice
Greeting
Working hours
Discount rules
Follow-up timing
Escalation rules
Supported languages
Order requirements
```

---

# 32. V1 Scope

Do not build every feature initially.

### V1 should include:

- Instagram DM integration
- Multi-tenant account mapping
- Conversation persistence
- Product catalog
- Product search
- Product recommendations
- Product details
- Price lookup
- Stock lookup
- Customer creation/update
- Basic order capture
- Human handoff
- AI/Human mode
- Basic analytics

### V1 flow

```text
DM
 ↓
Understand request
 ↓
Search catalog
 ↓
Recommend products
 ↓
Answer questions
 ↓
Check stock
 ↓
Capture order
 ↓
Human handoff when needed
```

---

# 33. V2

After validating V1:

- Automated follow-ups
- Abandoned inquiry recovery
- Order tracking
- Delivery integration
- Payment links
- Discount/promotion engine
- Upselling
- Cross-selling
- Customer segmentation
- Campaign automation
- Advanced analytics
- CRM integration
- WhatsApp handoff
- Website chat handoff

---

# 34. Demo Scenario

For a Salesync product demo, use a fashion brand.

### Demo conversation

```text
Customer:
Hi, I need a black dress for a wedding.

AI:
Absolutely! What's your budget?

Customer:
Around 8k.

AI:
Great. I found 3 black dresses within your budget.

[Product 1]
[Product 2]
[Product 3]

Customer:
I like the second one.

AI:
Great choice. It's PKR 7,200 and available in S, M and L.
Which size would you like?

Customer:
Medium.

AI:
Medium is available. Would you like to place the order?

Customer:
Yes.

AI:
Perfect. What's your name?

Customer:
Sarah.

AI:
And your delivery city?

Customer:
Lahore.

AI:
Thanks Sarah. Here's your order:

Noir Evening Dress
Size: Medium
Price: PKR 7,200
Delivery: Lahore

Would you like me to confirm it?

Customer:
Yes.

AI:
Your order has been placed successfully. Your order number is #SC-1042.
```

This demo demonstrates:

```text
Discovery
→ Recommendation
→ Inventory
→ Product selection
→ Order capture
→ Confirmation
→ Transaction
```

That is significantly stronger than demonstrating a simple FAQ chatbot.

---

# 35. Product Strategy

The Instagram agent should be positioned as:

> **AI Sales Employee for Instagram**

Not:

> Instagram chatbot.

The key differentiator is execution.

```text
Generic Chatbot
     ↓
Answers questions

Salesync AI Employee
     ↓
Understands customer
     ↓
Accesses business data
     ↓
Recommends products
     ↓
Checks inventory
     ↓
Captures order
     ↓
Updates CRM
     ↓
Follows up
     ↓
Escalates to human
```

The product should therefore focus on **revenue-generating workflows**, not just conversational AI.

---

# 36. Recommended Initial Niche

Start with:

## Fashion / Clothing E-commerce

Good secondary niches:

1. Beauty / Cosmetics
2. Jewelry
3. Shoes
4. Accessories
5. Home Decor
6. Fitness products

The architecture should remain generic enough to support these later, but the first production agent should be optimized for fashion e-commerce.

---

# 37. Success Criteria

The first production version should prove:

```text
1. Can the agent answer product questions accurately?
2. Can it recommend real products?
3. Can it verify inventory?
4. Can it capture an order?
5. Can it avoid duplicate/wrong orders?
6. Can it hand conversations to humans?
7. Can the business see conversations and orders?
8. Can the business measure AI-generated sales?
```

The ultimate metric is:

> **How many additional sales does the Instagram AI employee generate or recover?**
