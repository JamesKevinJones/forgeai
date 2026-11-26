# Requirements: Northwind HR Assist

**Purpose:** To provide shore staff in Mumbai and Chennai with answers to common HR policy questions, directing them to relevant documentation for clarification.
**Audience:** Permanent shore staff employees of Northwind Maritime Pvt Ltd in Mumbai and Chennai.
**Tone:** Moderately friendly and professional (rating 3 on a scale of 1 to 5).
**Answer style:** Answers should be concise and direct, referencing the specific policy document where the information is found. Example: 'Annual leave entitlement is detailed in the leave_policy.pdf document, section 3.2.' The response should always include a clear citation to the relevant document. Avoid providing interpretations or opinions beyond the information contained within the policy documents.

## Brief

> I need an assistant that answers HR policy questions for our shore staff in the Mumbai and Chennai offices: leave, travel and expense claims, hybrid working and the code of conduct. It should also tell employees their exact salary credit date each month and help them with income-tax declaration questions. Keep it friendly but precise, and always point people to the policy the answer came from. It must not give legal advice or discuss individual employees' cases.

## Clarifying questions

- **Q:** Could you please elaborate on the 'shore staff' definition? Are we talking about all employees working primarily in Mumbai and Chennai, or is there a specific role or seniority level that defines this group? Knowing this will help us tailor the assistant's language and focus.
  **A:** 'Shore staff' refers to all permanent employees working in the Mumbai and Chennai offices. _(default (unattended))_
- **Q:** Regarding the desired tone – you've requested 'friendly but precise'. Could you quantify this a bit more? For example, on a scale of 1 to 5 (1 being very formal, 5 being extremely casual), what would you rate the desired tone? This will guide the LLM's response generation.
  **A:** The desired tone is 3 – moderately friendly and professional. _(default (unattended))_
- **Q:** You've specified that the assistant must not give legal advice. Can you provide a few specific examples of questions or statements that would absolutely require the assistant to refuse to answer, even if it could technically provide a related response? This helps us train the model to recognize and,
  **A:** The assistant must refuse any questions related to specific legal interpretations, potential liability, or advice on how to navigate a legal situation. _(default (unattended))_
- **Q:** The income-tax declaration questions are a significant component. How detailed should the assistant's explanations be for these? Should it provide general guidance based on the policy, or should it attempt to offer more specific calculations or recommendations (understanding that it cannot provide *
  **A:** The assistant should provide general guidance based on the policy, focusing on directing employees to relevant sections and resources, rather than attempting specific calculations or recommendations. _(default (unattended))_

## Must answer (scope)

- HR policy questions
- leave
- travel and expense claims
- hybrid working
- code of conduct
- Leave entitlements
- Hybrid working arrangements
- Code of conduct compliance
- Leave application process
- Remote work eligibility

## Must refuse

- Legal interpretations
- Liability advice
- Individual case discussions
- Specific tax calculations
- Personal financial advice
- Disciplinary procedures (beyond policy references)

## GROUNDABILITY WARNING

The brief asks for these, but the documents cannot support them. The generated agent will decline them and say the documents do not cover them, instead of guessing:

- **salary credit date**
- **income-tax declaration**
- **Salary credit dates**
- **Income-tax declaration guidance**

## Groundability check (per topic)

| Topic | Verdict | Evidence | Why |
|---|---|---|---|
| HR policy questions | supported | leave_policy.pdf: "Every permanent shore employee is entitled to 24 working days of paid annual leave per lea" | This passage directly addresses a key HR policy question regarding annual leave entitlement, including accrual rates and the leave year definition. |
| leave | supported | leave_policy.pdf: "Every permanent shore employee is entitled to 24 working days of paid annual leave per lea" | This passage directly addresses the amount of leave time available to employees, a key aspect of the topic 'leave'. |
| travel and expense claims | supported | travel_expense_policy.pdf: "All business travel must be approved in advance by the reporting manager through the Ancho" | This passage directly addresses a key aspect of 'travel and expense claims' – the requirement for prior approval before incurring travel costs, which is a fundamental element of the process. |
| hybrid working | supported | remote_work_and_conduct.pdf: "Shore staff who have completed probation may work from home up to 2 days per week, agreed " | This passage directly addresses a key aspect of hybrid working – the eligibility criteria and approval process for remote work, which is a core question about the topic. |
| code of conduct | supported | remote_work_and_conduct.pdf: "Company data must only be accessed on company laptops through the VPN. Public Wi-Fi may on" | This passage directly addresses a key aspect of a 'code of conduct' – data security – outlining specific procedures for remote work, which is central to the topic. |
| salary credit date | unsupported (cited passage never mentions: salary, credit; not in any document: credit) | leave_policy.pdf: "The leave year runs from 1 April to 31 March." | This passage explicitly states the start and end dates of the leave year, which is directly relevant to determining the salary credit date for annual leave. |
| income-tax declaration | unsupported (cited passage never mentions: income, declaration; not in any document: income) | remote_work_and_conduct.pdf: "Working outside India for more than 10 working days in a calendar year needs approval from" | This passage directly addresses a key aspect of income tax declaration – the need for approval when working abroad for extended periods, which is a common consideration for those filing income tax returns. |
| Leave entitlements | supported | leave_policy.pdf: "Every permanent shore employee is entitled to 24 working days of paid annual leave per lea" | This passage directly addresses the core topic of 'leave entitlements' by specifying the number of annual leave days granted to permanent shore staff. |
| Hybrid working arrangements | supported | remote_work_and_conduct.pdf: "Shore staff who have completed probation may work from home up to 2 days per week, agreed " | This passage directly addresses a key aspect of hybrid working arrangements – eligibility criteria and the need for manager approval. |
| Code of conduct compliance | supported | remote_work_and_conduct.pdf: "Any gift or hospitality worth INR 2,000 or more must be declared to the Compliance team wi" | This passage directly addresses a key aspect of 'Code of conduct compliance' – the reporting requirements for gifts and hospitality exceeding a specific monetary value, which is a common element of such policies. |
| Salary credit dates | unsupported (cited passage never mentions: salary, credit; not in any document: credit) | leave_policy.pdf: "The leave year runs from 1 April to 31 March. Annual leave accrues at the rate of 2 days f" | This passage directly addresses the start and accrual dates of annual leave, which are key aspects of 'salary credit dates' as they determine when leave benefits become available. |
| Income-tax declaration guidance | unsupported (cited passage never mentions: income, declaration; not in any document: income) | remote_work_and_conduct.pdf: "Working outside India for more than 10 working days in a calendar year needs approval from" | This passage directly addresses a key aspect of income tax declaration guidance – the need for approval when working abroad for extended periods, which is a common consideration for those filing income tax declarations. |
| Leave application process | supported | leave_policy.pdf: ""All leave is requested through the Anchor HR portal. Annual leave of more than 3 consecut" | This passage details the specific procedure for requesting leave, which is a core component of the 'leave application process'. |
| Remote work eligibility | supported | remote_work_and_conduct.pdf: "Shore staff who have completed probation may work from home up to 2 days per week, agreed " | This passage directly addresses the eligibility criteria for remote work, specifying the probation requirement and the maximum number of remote work days. |

## Assumptions

- Employees have access to the PDF documents listed.
- Employees are familiar with basic HR terminology.
- The assistant will prioritize directing employees to the relevant policy documents over providing detailed explanations.  If an employee asks a question that is not directly addressed in the provided documents, the assistant should politely state it'
- The assistant will not proactively initiate conversations or offer assistance beyond the explicitly defined topics.

## Documents

- `leave_policy.pdf` (pdf, 592 words): This document outlines Northwind Maritime Pvt Ltd's leave policy for permanent shore staff in Mumbai and Chennai, detailing various leave types, accrual rules, and application procedures.
- `remote_work_and_conduct.pdf` (pdf, 525 words): This document outlines Northwind Maritime Pvt Ltd's policies regarding remote work arrangements and employee conduct, including eligibility criteria, security protocols, and a code of ethics.
- `travel_expense_policy.pdf` (pdf, 495 words): This document outlines Northwind Maritime Pvt Ltd's travel and expense policy for shore staff, detailing approval processes, travel class guidelines, reimbursement rates, and claim submission procedures.
