# External traffic measurements: what we have, what Google offers, what we may use
For board review. 2 January 2027. Desk study only: nothing was bought, no Google data was collected, no private or exam file was opened,
and the running map comparison was not touched. The proposed design is in [ARCHITECTURE.md](ARCHITECTURE.md).

**How sure we are.** VERIFIED = read in our own code or on the provider's own page. REPORTED = seen only in search extracts or on another company's page.
ASSUMED = our judgement. UNKNOWN = not found. This is a reading of published terms by a non-lawyer, not legal advice.

## Answer in short
1. **The driving times we already use very probably come from Google Maps**, bought through Firecrawl. They are Google-style *predictions* for one future Tuesday, not recorded journeys.
   They helped to set the number of trips and the road speeds, so they also shaped the trips in the car-by-car simulation.
2. **Our right to keep using them is unclear.** Recommendation: freeze them. No new use, no new tuning, no new collection, until the supplier answers in writing.
3. **Google Routes API: technically possible and cheap, but do not use it.** We found no permission to store its travel times, and the terms forbid using them with a non-Google map. Our map is OpenStreetMap.
4. **Google Roads Management Insights (RMI): made for road authorities.** Possible only if a body that manages Ulaanbaatar's roads is the customer. Whether it works in Mongolia is UNKNOWN.
5. **Our own recorded journeys and junction counts should be the primary evidence.** They are also the only kind that can tell *why* the simulation is wrong. A travel time alone cannot.
6. The next step costs no money and needs no outside data: hide known faults in the simulation and test whether our diagnosis method finds them.

## 1. Audit of the driving times we already have

### Where they came from
| question | answer | level |
|---|---|---|
| Collected when | 30 December 2026, 04:47 to about 05:57 UTC | VERIFIED |
| Through whom | Firecrawl, data provider `firecrawl-maps`, service `businesses/directions` | VERIFIED |
| How many | 54 requests: 4 trials, 40 for tuning, 10 for the version 3 exam | VERIFIED |
| For what moment | Departure Tuesday **12 January 2027**: 08:30 (36), 03:00 (16), 18:30 (2, trials only) | VERIFIED |
| What they are | A *prediction* made two weeks ahead, with a "typical" lowest and highest time. Not a measurement of any real car | VERIFIED |
| Underlying provider | **Very probably Google Maps.** The supplier only writes "Maps". But its answers carry place codes whose first bytes (`1a 12 09`) match Google's format for a coordinate, its settings `hl` and `gl` are Google's names, and its notes say "'s traffic model" with a name missing in front | signs VERIFIED, conclusion ASSUMED |
| Stored where | `city/private/`, never committed to this public repository (checked in the full history) | VERIFIED |

Three weaknesses follow, whatever the licence says:
- **One weekday, one peak time.** Nothing about other weekdays, midday or evening.
- **A special date.** Press reports place 12 January 2027 inside the winter holiday for primary and middle schools, which return on 18 January ([dnn.mn](https://dnn.mn/article/6a6829e6552c386c36d2a829), [yolo.mn](https://www.yolo.mn/news/13044), REPORTED). We do not know whether the prediction took that into account.
- **Different years are mixed.** The junction counts come from a 2022 JICA report that uses 2019 counts ([sources](../../../data/sources.md)); the driving times describe January 2027.

### Usage rights
| question | finding | level |
|---|---|---|
| Firecrawl's rule | Each provider's data follows that provider's own terms plus Firecrawl's [third-party data terms](https://www.firecrawl.dev/terms/third-party-data); the user is responsible | REPORTED |
| Terms for the "Maps" provider | The providers named in the search extract do not include it. We could not open the page itself | UNKNOWN |
| Do Google's terms bind us, who never signed with Google? | A legal question we cannot answer | UNKNOWN |
| If they do | Storing travel times and using them with a non-Google map would conflict with them (section 2) | VERIFIED text |

### How precisely they influenced our demand
"Demand" means how many car trips there are and between which areas. The tuning program (`city/scripts/calibrate.py`) had **51 pieces of evidence**:

| evidence | pieces | error allowed (ASSUMED in the code) |
|---|---|---|
| rush-hour driving times | 25 | 20 % |
| empty-road driving times, 03:00 | 15 | 20 % |
| junction counts | 10 | 25 % |
| average trip length, 6.0 km (ASSUMED) | 1 | 25 % |

So **40 of 51 pieces were driving times**. All were fitted together to 26 unknown settings. 120 trial models were adjusted in 4 rounds, and the best 20 kept:

| setting | first guess | after tuning: middle (range of the 20) | how much the evidence narrowed it |
|---|---|---|---|
| **car trips per hour** | 90,000 | **88,800 (71,000–113,000)** | 64 % |
| road capacity, multiplier | 1.0 | 0.72 (0.55–0.98) | 48 % |
| speed factor, outer city | 0.80 | 0.62 | 43 % |
| capacity factor, centre | 0.80 | 0.80 | 40 % |
| delay per traffic light | 25 s | 26.7 s | 40 % |
| how fast car use falls away from the centre | 15 km | 14.2 km | 34 % |
| speed factor, inner city | 0.70 | 0.57 | 25 % |
| minutes added for parking | 1.5 | 1.76 | 21 % |
| how far people are willing to drive | 10 min | 13.2 min | 19 % |
| how sharply roads slow down when full | 1.0 | 1.24 | not narrowed |

(The other 16 settings share out homes and jobs over areas.) While tuning, the error fell from 88 % to 25 % for rush-hour times, 36 % to 22 % for empty roads and 51 % to 33 % for junctions.

What this means:
- **The total number of trips hardly moved** (90,000 to 88,800). The evidence, times and counts together, mainly reduced the uncertainty. Speeds and capacity moved much more.
- **More trips and shorter trips give nearly the same picture.** Among the 20 kept models, trip number and "how far people drive" move in opposite directions (correlation −0.69). The evidence cannot choose between them.
- **We cannot state the exact share that belongs to the driving times.** That needs the tuning repeated with the times left out, and again with the counts left out. It was not done: it would open private data.
- **The exam used the same kind of data.** Version 1 failed (40 % error), version 2 failed (23 %), version 3 passed: routes median error **11 %, 10 of 10 in range**; junctions **11 %, 5 of 6** (`city/results/exam.txt`).
  The 15 earlier exam routes were moved into tuning. So the pass shows that the static model agrees with *predictions from the same supplier*, not yet with real journeys.
- **The car-by-car simulation inherits this.** Its 87,841 trips come from that tuned model. It has never taken an exam of its own; every result from it is a SOFTWARE TEST.

**A real example of why times are not enough.** At Төв шуудан the map let cars use a slip road in a way the owner confirmed is impossible and illegal. In the older static trips about 670 of 1,703 west–east trips per hour went that way (MODEL ESTIMATE).
The static model passed its driving-time and junction exam with this fault inside.

## 2. Google Routes API
A paid service: a program asks for a route and receives a distance and a travel time.

| question | finding | level |
|---|---|---|
| Works in Mongolia? | Mongolia is listed with driving and a traffic layer ([coverage](https://developers.google.com/maps/coverage)). No Mongolia entry seen on the Routes API's own page. Mongolia is not a [prohibited territory](https://cloud.google.com/maps-platform/terms/maps-prohibited-territories) | REPORTED / VERIFIED |
| Past journeys? | No. For cars only now or the future (up to a year). History cannot be bought later | REPORTED |
| What a "traffic" time is | A prediction from past averages, mixed with live traffic when the departure is near ([traffic model](https://developers.google.com/maps/documentation/routes/traffic-model)) | REPORTED |
| Stated accuracy | None found. Google says it is for planning only and may differ from real conditions. Studies elsewhere mostly report fair agreement (for example [Ecuador](https://www.scitepress.org/Papers/2020/95945/95945.pdf)), but are small. None found for Ulaanbaatar | REPORTED |
| Price | With traffic: 5,000 requests a month free, then $10 per 1,000 ([prices](https://developers.google.com/maps/billing-and-pricing/pricing)). A matrix counts every start–end pair. Needs a billing account | REPORTED |
| Eligibility | Any person or company that accepts the terms | VERIFIED |

**Price is not the obstacle; permission is.** From the [main terms](https://cloud.google.com/maps-platform/terms) and [service-specific terms](https://cloud.google.com/maps-platform/terms/maps-service-terms) (VERIFIED):

| what we would want to do | what the terms say | result |
|---|---|---|
| store travel times as calibration or exam data | No storing "outside the services" (3.2.3(a)) and no caching unless expressly allowed (3.2.3(b)). For Routes API only coordinates may be kept, up to 30 days (20.3). Travel time is not on that list | **not permitted as written** |
| compare them with our OpenStreetMap network | "must not use Google Maps Content from the Routes API in conjunction with a non-Google map" (20.2) | **not permitted as written** |
| tune or validate a model | No use "to improve machine learning and artificial intelligence models … including to train, test, validate or fine-tune the models" (3.2.3(c)(vii)). "The models" is not defined, so it is unclear whether a traffic simulation counts | **unclear, high risk** |
| publish results made from them | "will not create content based on Google Maps Content" (3.2.3(c)) | **high risk** |
| a person looks at Google Maps by eye to understand a place | A different product with its own terms, which we did not read | UNKNOWN; not evidence in any case |

**Verdict: do not use**, unless Google agrees in writing to storage, simulation use with OpenStreetMap, and publication of summary results.

## 3. Google Roads Management Insights (RMI)
Google measures travel times on roads chosen by the customer and delivers them to an online database.

| question | finding | level |
|---|---|---|
| For whom | Use only "to improve the safety, efficiency, and sustainability of road networks … that it manages or in which it has a direct stake" ([terms](https://cloud.google.com/terms/maps-platform/maps-analytics-service-terms), 7 December 2026) | VERIFIED |
| Private companies | Google now also offers it to logistics and roadside-assistance companies ([Google blog](https://cloud.google.com/blog/products/data-analytics/google-earth-ai-models-and-datasets-in-bigquery)) | VERIFIED |
| Our project by itself | We manage no roads, so we do not appear to qualify | ASSUMED |
| Ulaanbaatar or Mongolia | No list of countries found. Coverage of Routes API does not prove coverage of RMI | UNKNOWN |
| History before registration | None; collection starts when a road is registered. Quiet roads can be dropped ([guide](https://developers.google.com/maps/documentation/roads-management-insights/guidelines)) | REPORTED |
| Use in a model | Current terms **allow** it "as an input into a statistical or machine learning model" (1.4). Simulation is not mentioned | VERIFIED |
| Keeping the data | Only temporarily, as the order form allows; then it must be deleted, also when something was made from it (1.2, 1.3) | VERIFIED |
| Cost | Price by contract. One reseller advertises from €36,000 a year ([Localyse](https://localyse.eu/google-roads-management-insights)) | REPORTED |

**Verdict: the better legal fit, but not for us alone.** Two conflicts to note: the project was set up to work *without* data from government institutions, and the deletion duty means an exam built on RMI could not be repeated later.
If the city ever becomes a partner, ask Google about it then.

## 4. Possible sources compared
| source | real journeys? | may we keep it? | tells us *why* the model is wrong? | proposed role |
|---|---|---|---|---|
| own recorded journeys, with consent | yes | yes | partly: route, stops, speed by section | **primary** |
| own junction counts from video | yes | yes, after a privacy check | yes: flow, queue, light timing | **primary** |
| existing driving times via Firecrawl | no, predictions | unclear | no | frozen; history of the static model only |
| published counts (JICA and others) | yes, but old | they are published | partly | diagnostic only, as decided |
| Google Routes API | no, predictions | not as written | no | none |
| Google RMI | summary of real cars | only temporarily | partly: by road section | only through a city partner |

## 5. What would own measurements cost?
Money for equipment is not the main cost; people's time is. Details and assumptions are in the architecture.

| stage | size | time on the road (ASSUMED 2-hour shifts) |
|---|---|---|
| pilot | 2 corridors, 3 mornings; 1 junction filmed | about 12 hours driving + 4 filming |
| first full round, morning only | 16 corridors, 5 to 10 weekdays | 160 to 320 hours driving |
| midday and evening | same again for each | only when the model has midday and evening trips; today it has only the morning |

On 31 December the owner decided that no visits or filming are planned ([guide](../observe/GUIDE.md)). This report does not change that. It describes what would be needed.

## 6. Decisions for the board and the owner
| # | question | our recommendation |
|---|---|---|
| 1 | What to do with the existing driving times? | Freeze them: no new use, tuning or collection. Keep the version 3 result, labelled "agrees with provider predictions". Replace them when own journeys exist |
| 2 | Ask Firecrawl? | Yes. The owner sends a short question: who is the source, may we store the times, use them to tune and check a simulation, and publish summaries? We can write the text |
| 3 | May the planned new demand calibration use these times as "training observations"? | Not until question 2 is answered. **This affects the building-based calibration proposal** |
| 4 | Google Routes API? | No |
| 5 | Google RMI? | Not now; only with a city partner |
| 6 | Test the diagnosis method with hidden faults in the simulation? | Yes. After the present comparison, no outside data |
| 7 | Plan a small pilot of own journeys and one junction? | Yes in principle. Needs volunteers, so the owner decides if and when |
| 8 | Measure separately what the times and the counts each contributed? | Only if the board wants it: it means a one-time use of frozen data |

## 7. What we could not check
- Pages on developers.google.com, firecrawl.dev and localyse.eu could not be opened from here. Those facts come from search extracts and must be read at the source before any decision that depends on them.
- The supplier's own source, RMI in Mongolia, Google's consumer terms, Mongolian rules on filming and on location data: UNKNOWN.
- Prices and terms change. Everything here is as seen on 2 January 2027.
