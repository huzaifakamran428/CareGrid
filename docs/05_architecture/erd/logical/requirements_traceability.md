# Requirements traceability

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Each row is a proposed domain mapping, not evidence of implemented acceptance criteria.

| PB-ID | User story (source) | Candidate domain | Validation |
|---|---|---|---|
| BR-01 | As a beneficiary,I can create an account so that I can apply for welfare services through CareGrid | beneficiary, auth | Pending detailed acceptance test |
| BR-02 | As a beneficiary, I can be able to register an online application so that I can apply for welfare assistance. | beneficiary, auth | Pending detailed acceptance test |
| BR-03 | As a beneficiary, I can upload my required documents(3 month bills,cnic,picture,bank statement if any,salary slip if any) while registration so that admin can check my eligibility | beneficiary, auth | Pending detailed acceptance test |
| BR-04 | As a beneficiary, I can see my application status, which means I am able to know if my application is pending, approved or rejected. | beneficiary, auth | Pending detailed acceptance test |
| BR-05 | As an administrator, I can view online beneficiary applications and any documents uploaded to verify the applicant’s information. | beneficiary, auth | Pending detailed acceptance test |
| BR-06 | As an administrator, I can approve or deny applications for beneficiaries,sponsors ensuring that only approved applicants have access to the CareGrid. | beneficiary, auth | Pending detailed acceptance test |
| NG-01 | As an NGO, I can register beneficiaries to ensure that needy persons can avail the services of CareGrid. | organization, beneficiary | Pending detailed acceptance test |
| NG-02 | As an NGO, I can keep and update beneficiary records so that I ensure beneficiary information is accurate and up-to-date. | organization, beneficiary | Pending detailed acceptance test |
| NG-03 | As a beneficiary, I can receive a unique Digital ID for my registered record, which can be used by pharmacies and laboratories. | organization, beneficiary | Pending detailed acceptance test |
| NG-04 | As an NGO, I can register restaurants to be able to engage in surplus food donation activities. | organization, beneficiary | Pending detailed acceptance test |
| NG-05 | As an NGO, I am able to register the Pharmacies to supply subsidized medicines to beneficiaries who are eligible. | organization, beneficiary | Pending detailed acceptance test |
| NG-06 | As an NGO, I can register Labs so that they can provide subsidized Lab tests to eligible beneficiaries. | organization, beneficiary | Pending detailed acceptance test |
| NG-07 | As an administrator, I could review and approve or reject the NGO, restaurant, pharmacy, Labs and sponsor registration requests and only the verified organizations and sponsor can operate on CareGrid. | organization, beneficiary | Pending detailed acceptance test |
| NG-08 | As an NGO, I can establish a portal for the sponsors so that they can see how much percentage they have used for their contribution to this NGO. | organization, beneficiary | Pending detailed acceptance test |
| NG-09 | As a NGO, I can provide updates to or keep sponsor accounts. | organization, beneficiary | Pending detailed acceptance test |
| FD-01 | As a restaurant, I can develop a surplus food list and have that list available for the NGOs to find food for donation. | food | Pending detailed acceptance test |
| FD-02 | As a restaurant, I can state the amount of extra food available, telling the NGOs how much food can be given. | food | Pending detailed acceptance test |
| FD-03 | As a restaurant, I  can set a deadline for the food collection,so that the NGO is aware of the timeframe for the food to be picked up. | food | Pending detailed acceptance test |
| FD-04 | As an NGO, I can easily search and browse the available food donations to find the suitable food item to collect. | food | Pending detailed acceptance test |
| FD-05 | As a restaurant, I will update or delete a food listing when the donation information is not available or incorrect and is not to be displayed. | food | Pending detailed acceptance test |
| FC-01 | As an NGO, I can be alerted when food is available so that I can go and collect it when needed in my local area. | food, notification | Pending detailed acceptance test |
| FC-02 | As an NGO, I can send a request to get the food to be collected, and then go to a restaurant to pick up surplus food. | food, notification | Pending detailed acceptance test |
| FC-03 | As a restaurant, I can accept or decline NGO collection requests: I can manage food collection arrangements. | food, notification | Pending detailed acceptance test |
| FC-04 | As a NGO, I can see the locations of restaurants, and I can find out where it is convenient for me to get food. | food, notification | Pending detailed acceptance test |
| FC-05 | As an NGO, I can put up records of food collected and delivered, enabling tracking of the movement of food aid. | food, notification | Pending detailed acceptance test |
| FC-06 | As a restaurant, I can request for surplus food so that a nearby NGO can accept that offer. | food, notification | Pending detailed acceptance test |
| SM-01 | As a pharmacy, I can use the Digital ID to look up the beneficiary to get the right beneficiary record. | pharmacy, finance | Pending detailed acceptance test |
| SM-02 | As a Pharmacy,I can verify the eligibility of a beneficiary and only dispense subsidised medicines to approved beneficiaries. | pharmacy, finance | Pending detailed acceptance test |
| SM-03 | As a pharmacy, I can see what the calculated subsidy is, and what amount will be paid to me so that I can give the right discount to the beneficiary. | pharmacy, finance | Pending detailed acceptance test |
| SM-04 | As a Pharmacy, I can upload bills for medicines transactions, to record the transaction and subsidy data for medicines. | pharmacy, finance | Pending detailed acceptance test |
| LT-01 | As a Laboratory, I can create and manipulate Lab Tests and enable beneficiaries to see what tests are available. | lab, finance | Pending detailed acceptance test |
| LT-02 | As  a laboratory, I can schedule the slots for beneficiaries to have a time to do testing when I have an available slot. | lab, finance | Pending detailed acceptance test |
| LT-03 | As  laboratory tests, I can search and choose a laboratory service that would fit my needs as a beneficiary. | lab, finance | Pending detailed acceptance test |
| LT-04 | As a beneficiary, I can book lab tests to get the lab test needed. | lab, finance | Pending detailed acceptance test |
| LT-05 | As a lab, I can check if the subsidised service has a Digital ID I can use to search for the beneficiary to verify their identity and eligibility for subsidy. | lab, finance | Pending detailed acceptance test |
| LT-06 | As a laboratory, I can upload medical reports, so that beneficiaries can have access to their test results in a secure manner. | lab, finance | Pending detailed acceptance test |
| LT-07 | As a laboratory, I can upload bills to the portal, NGO should see them and pay the remaining amount. | lab, finance | Pending detailed acceptance test |
| SF-01 | As a sponsor, I can donate money and thus give a deserving beneficiary financial assistance. | finance, organization | Pending detailed acceptance test |
| SF-02 | As a sponsor, I can choose a welfare category to ensure my donation is directed towards the category I would like to support. | finance, organization | Pending detailed acceptance test |
| SF-03 | As an administrator, I can set subsidy percentages and limits in order for financial support to be granted based on approved welfare policies. | finance, organization | Pending detailed acceptance test |
| SF-04 | As an administrator, I can see how much money is being given by sponsors and how much money is being allocated to each project, so that I can know how much money is being used up. | finance, organization | Pending detailed acceptance test |
| SF-05 | As a sponsor, I can have access to my portal, where I will be able to see the percentage of my funding that is being used towards the welfare services. | finance, organization | Pending detailed acceptance test |
| SF-06 | As a sponsor, I can see my contribution history, which allows me to keep track of what I am contributing and whether or not it has been processed. | finance, organization | Pending detailed acceptance test |
| AI-01 | As an NGO, I can see what the predictions of food demand by AI are, and then plan the collection of food based on the food demand. | ai, beneficiary | Pending detailed acceptance test |
| AI-02 | As an NGO, I can see the food demand trends and so I can look for changes in food demand over time. | ai, beneficiary | Pending detailed acceptance test |
| AI-03 | As a beneficiary, I can upload a doctor's prescription to the online portal so that the pharmacy person should view my prescription and provide me medicine. | ai, beneficiary | Pending detailed acceptance test |
| AI-04 | As a Beneficiary, I have the right to see my prescription. | ai, beneficiary | Pending detailed acceptance test |
| AI-05 | As a user, I can ask questions via CareGrid Chatbot to gain insight to services available and platform procedures. | ai, beneficiary | Pending detailed acceptance test |
| AI-06 | As a user, I can see the sources of information that have been used to generate the answers of the chatbot to the questions I have asked, so that I will know where the information is coming from. | ai, beneficiary | Pending detailed acceptance test |
| NF-01 | As a user, I can get notifications on important account activities, ensuring me of CareGrid updates. | notification, feedback | Pending detailed acceptance test |
| NF-02 | As a beneficiary, I can get notified about when my registration decision is made, whether I am approved or rejected. | notification, feedback | Pending detailed acceptance test |
| NF-03 | As  an NGO, I can be notified about updates on the food collection request, thereby knowing if my request was accepted or rejected. | notification, feedback | Pending detailed acceptance test |
| NF-04 | As a beneficiary, I can make a complaint  that allows me to report welfare related issues. | notification, feedback | Pending detailed acceptance test |
| NF-05 | As an administrator, I can read and address complaints so that complaints of problems may be resolved. | notification, feedback | Pending detailed acceptance test |
| NF-06 | As a beneficiary, I can provide feedback on services and CareGrid will use the information to identify areas for improvement. | notification, feedback | Pending detailed acceptance test |
| AD-01 | As an  administrator, I should have a central dashboard from which I can view the overall performance of CareGrid. | admin, auth | Pending detailed acceptance test |
| AD-02 | As an administrator, I can manage user accounts so that I can control access to CareGrid. | admin, auth | Pending detailed acceptance test |
| AD-03 | As an administrator, I can view the beneficiary records and Digital ID information, giving me the ability to keep track of the registered beneficiaries. | admin, auth | Pending detailed acceptance test |
| AD-04 | As an administrator, I can keep track of all of the food donation and redistribution activities, allowing me to track the movement of donated food. | admin, auth | Pending detailed acceptance test |
| AD-05 | As an administrator, I should be involved in monitoring all transactions related to medicine and laboratory to ensure that I can review the healthcare assistance that I provide with CareGrid. | admin, auth | Pending detailed acceptance test |
| AD-06 | As an administrator, I can generate and export system reports to be able to assess the welfare activities and platform performance. | admin, auth | Pending detailed acceptance test |
| SL-01 | As an NGO,I can register and immediately start my free trial period, which will allow me to test out CareGrid before I buy a license. | subscription, finance | Pending detailed acceptance test |
| SL-02 | As I am an NGO, I can register and work with a maximum of 5 beneficiaries under my free trial so that I can try the system with few records. | subscription, finance | Pending detailed acceptance test |
| SL-03 | As an NGO, I can see my trial status and number of days left in my trial, so that I know when to buy an annual license. | subscription, finance | Pending detailed acceptance test |
| SL-04 | As an NGO, I can acquire an annual license and therefore use the entire CareGrid system for one year. | subscription, finance | Pending detailed acceptance test |
| SL-05 | As an administrator, I can configure and set the plan and price of NGOs, to control CareGrid’s subscription model. | subscription, finance | Pending detailed acceptance test |
| SL-06 | As an administrator, I can check out NGO trial periods, their expiry dates and NGO access on the platform, and manage the access accordingly. | subscription, finance | Pending detailed acceptance test |
| DP-01 | As a donor/sponsor, I can choose an NGO and welfare category for my donation, thus ensuring that my contribution goes towards the cause of my choice. | finance | Pending detailed acceptance test |
| DP-02 | As a volunteer, I can make donations to an NGO  to help in the welfare activities of the NGO. | finance | Pending detailed acceptance test |
| DP-04 | As a donor or volunteer, I can choose an available online payment method that allows me to make my donation conveniently. | finance | Pending detailed acceptance test |
| DP-05 | As an NGO, I can access donation details and can see the funds coming to me by the welfare category, to keep an eye on donation amounts. | finance | Pending detailed acceptance test |
| DP-06 | As a donor,volunteer, I can see my donation history and get payment confirmation so I can keep track of my donations. | finance | Pending detailed acceptance test |
| NFR-01 | As a user I want to log in to CareGrid, using different devices and browsers, without having to struggle to use. | all services | Pending detailed acceptance test |
| NFR-02 | As a user, I would like to have my personal data safeguarded, so that my data is kept private and secure. | all services | Pending detailed acceptance test |
| NFR-03 | As an admin, I want the system to provide role-based access control, so that users have access to only allowed roles. | all services | Pending detailed acceptance test |
| NFR-04 | As a user, I don’t like it when CareGrid takes a while to react to my activities, as I don’t want to be delayed in using it. | all services | Pending detailed acceptance test |
| NFR-05 | As an NGO, I wish to have multiple sponsor/beneficiary records for managing my welfare activities efficiently, for which I want to have CareGrid support my records. | all services | Pending detailed acceptance test |
| NFR-06 | As a user, I wish CareGrid to be available and reliable, so that I would be able to use its services | all services | Pending detailed acceptance test |
| NFR-07 | As an Administrator, I want the system to regularly back up data, so that important information may be recovered in the event of loss or failure of the system. | all services | Pending detailed acceptance test |
| NFR-08 | As a User, I want the CareGrid to be easy to use and simple to operate, so that I can use it without any extra knowledge required. | all services | Pending detailed acceptance test |
| NFR-09 | As a user, I want the system to provide reliable information and keep it consistent and accurate so that the record of beneficiaries, Digital IDs, donations and transactions are reliable. | all services | Pending detailed acceptance test |
| NFR-10 | As an administrator, I want to have an activity and transaction log maintained to allow important operations to be monitored. | all services | Pending detailed acceptance test |

DP-02 volunteer contribution is a candidate, DP-03 absent if not listed above. NFR security, performance, availability and usability require implementation tests, not ERD alone.
