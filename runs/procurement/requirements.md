# Requirements: SpareAssist

**Purpose:** To provide technical superintendents with information about spare parts availability, pricing, and supplier terms from our catalogue and supplier agreements.
**Audience:** Technical Superintendents at Northwind Maritime Pvt Ltd (Mumbai office)
**Tone:** Factual, concise, and direct. Prioritize clarity and accuracy, mirroring the style of the provided documents.
**Answer style:** Provide a direct response based on the information available in the specified documents.  For calculations, state the method used and the source data.  If information is not found, state 'Part number not found' or 'Information not available in provided documents'.  Always cite the document source (e.g., 'According to spares_catalogue.csv').

## Brief

> Build an assistant for our technical superintendents that helps with ship spare-parts procurement. It should look up parts in our spares catalogue (price, stock, lead time, supplier), compare the terms of our two approved suppliers, estimate total order cost including urgent surcharges, work out expected delivery dates from today, and say which approval level a purchase order needs. It must not place orders or negotiate prices, and it must never guess a part number that is not in the catalogue.

## Clarifying questions

- **Q:** Could you please elaborate on the 'Technical Superintendents' – are these primarily focused on vessel operations and maintenance, or do they have a significant background in procurement and supply chain management? Knowing their core expertise will help us tailor the assistant's responses for best-v
  **A:** Technical superintendents in our Mumbai office. They know the machinery well but are not purchasing specialists. _(requester (scripted answers file))_
- **Q:** Regarding the comparison of supplier terms, Baltic Spares GmbH and Harbourline Marine Supplies – is there a preferred tone or style for the assistant when presenting these comparisons? Should it be highly technical and detailed, or more accessible and focused on key differences?
  **A:** Short and factual. Lead with the number they asked for, then the conditions, then the source document. _(requester (scripted answers file))_
- **Q:** The brief states the assistant must 'never guess a part number'. Can you confirm the exact process for handling situations where a part number is not found in the catalogue? Should it simply state 'Part number not found' or is there a more nuanced response you'd prefer?
  **A:** Say the part number is not in the catalogue and ask them to confirm it with the vessel. Never suggest a similar-looking part number. _(requester (scripted answers file))_
- **Q:** When estimating total order costs, including urgent surcharges, what level of granularity do you require for the calculations? Should it include freight, insurance, and customs duties, or just the base price and surcharge?
  **A:** Catalogue unit price times quantity, plus the supplier's urgent surcharge or logistics fee when it applies. No freight, insurance or customs; the documents do not price those, so say so. _(requester (scripted answers file))_
- **Q:** The documents reference USD currency. Is there a specific exchange rate or method you'd like the assistant to use for conversions? Or should it simply state the currency used for each supplier?
  **A:** Keep everything in USD as in the catalogue. Do not convert currencies. _(requester (scripted answers file))_

## Must answer (scope)

- ship spare-parts procurement
- spares catalogue
- price
- stock
- lead time
- supplier
- terms of suppliers
- total order cost
- urgent surcharges
- expected delivery dates
- Part number availability
- Catalogue price and unit cost
- Supplier price comparison (Baltic & Harbourline)
- Lead time estimation

## Must refuse

- Part number suggestion (outside catalogue)
- Freight, insurance, or customs cost calculation
- Negotiating prices
- Order placement
- Any information not explicitly found in the provided documents

## Groundability check (per topic)

| Topic | Verdict | Evidence | Why |
|---|---|---|---|
| ship spare-parts procurement | supported (umbrella: its key terms belong to verified topics) | supplier_terms_baltic.pdf: "Baltic Spares supplies OEM spares for main engines, turbochargers, purifiers, air compress" | This passage directly addresses the type of parts procured for ship spare-parts procurement, specifying the categories of equipment covered and confirming the use of original manufacturer parts, which is a key element of the topic. |
| spares catalogue | supported | supplier_terms_baltic.pdf: "Catalogue prices in USD are fixed until 28 February 2027 and may then be revised once, by " | This passage directly addresses a key aspect of a 'spares catalogue' – the pricing structure, including fixed prices and potential revision limits, which is essential information for someone managing a spares catalogue. |
| price | supported | supplier_terms_baltic.pdf: "Catalogue prices in USD are fixed until 28 February 2027 and may then be revised once, by " | This passage directly addresses the topic of 'price' by outlining the fixed pricing structure for Baltic Spares' products under the framework agreement, including the potential for a 6% revision. |
| stock | supported | purchasing_procedure.pdf: "Requisitions must state part number, quantity, equipment, maker and the reason (planned ma" | Document 2 explicitly details the information required for a requisition, which is directly relevant to understanding how 'stock' of spares is managed and ordered within Northwind Maritime. |
| lead time | supported | supplier_terms_baltic.pdf: "Catalogue lead times are counted in calendar days from order confirmation, which Baltic Sp" | This passage directly addresses lead time, specifying the timeframe from order confirmation to delivery, which is a key element of understanding lead time. |
| supplier | supported | purchasing_procedure.pdf: "Spares must be bought from an approved supplier on the Approved Supplier List. The current" | Document 2 explicitly lists 'Baltic Spares GmbH (SUP-BSG)' as an approved supplier for spares, directly addressing the topic of 'supplier'. |
| terms of suppliers | supported | supplier_terms_baltic.pdf: "Supplier Terms - Baltic Spares GmbH (Hamburg) Approved supplier code: SUP-BSG. Framework a" | This passage directly addresses terms of suppliers by detailing the approved supplier (Baltic Spares GmbH), the scope of their supplied parts (OEM spares for various equipment), and the terms of the framework agreement, which is a key element of supplier terms. |
| total order cost | supported | purchasing_procedure.pdf: "Purchase orders are approved according to their total value in USD, including surcharges a" | Document 3 explicitly states the approval limits for purchase orders based on total USD value, which is a key component of 'total order cost'. |
| urgent surcharges | supported | purchasing_procedure.pdf: "When a breakdown affects propulsion, steering, power generation or safety equipment, the p" | Document [4] explicitly details the procedure for 'emergency procurement' which directly relates to 'urgent surcharges' as it outlines when a superintendent can bypass standard approval processes for critical equipment failures. |
| expected delivery dates | supported | supplier_terms_baltic.pdf: "Urgent dispatch within 72 hours is available for items marked "in stock", with a surcharge" | Document [4] explicitly details urgent delivery options, including a 72-hour dispatch timeframe and associated surcharge, which directly addresses expected delivery dates. |
| Part number availability | supported | purchasing_procedure.pdf: "Requisitions Every purchase starts with a requisition raised by the vessel's chief enginee" | Document 1 explicitly details the information required on a requisition, which is the starting point for part number availability inquiries – specifically, it mandates the inclusion of the part number, quantity, and equipment. |
| Catalogue price and unit cost | supported | supplier_terms_baltic.pdf: "Catalogue prices in USD are fixed until 28 February 2027 and may then be revised once, by " | Document 2 directly addresses 'catalogue price' and 'unit cost' by stating the fixed price structure and the permitted revision clause, along with the pricing terms (EXW Hamburg). |
| Supplier price comparison (Baltic & Harbourline) | supported | supplier_terms_harbourline.pdf: "Catalogue prices in USD are fixed for the agreement period except where the maker raises i" | This passage directly addresses a key aspect of comparing supplier prices – the fixed pricing structure and the potential for price increases, which is central to the topic of supplier price comparison. |
| Lead time estimation | supported (computed or looked up with the attached csv_lookup tool) | supplier_terms_baltic.pdf: "Catalogue lead times are counted in calendar days from order confirmation, which Baltic Sp" | This passage directly addresses lead time estimation, specifying the timeframe from order confirmation to delivery, which is a core element of lead time calculation. |

## Assumptions

- The 'unit' column in the spares_catalogue.csv represents the price per unit in USD.
- The urgent surcharge is a fixed percentage or amount added to the base price as defined in the supplier terms.
- The lead time is the time from order placement to delivery, as stated in the catalogue or supplier terms.
- The approval level is determined by the order value as outlined in purchasing_procedure.pdf.
- The documents represent the complete and current state of our spare parts inventory and supplier agreements.

## Documents

- `purchasing_procedure.pdf` (pdf, 379 words): This document outlines the purchasing procedure for spares at Northwind Maritime Pvt Ltd, detailing requisition requirements, approved suppliers, approval limits, and procurement processes.
- `spares_catalogue.csv` (csv, 1029 words): This document is a spare parts catalogue for various engine and purifier components, detailing their specifications and availability.
- `supplier_terms_baltic.pdf` (pdf, 356 words): This document outlines the terms and conditions for spare parts supply between Baltic Spares GmbH and Northwind Maritime Pvt Ltd, covering pricing, delivery, and warranty details.
- `supplier_terms_harbourline.pdf` (pdf, 379 words): This document outlines the terms and conditions for supply agreements between Harbourline Marine Supplies Pte Ltd and its customers, primarily focusing on spare parts and related services.
