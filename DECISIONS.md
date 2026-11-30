# Decisions for the spring summary

## 1. The visit

I would send the technician to **Riverbend Farm (S07)**. The wind speed changed a lot after the anemometer was replaced on 26 March. Before the replacement, its daily ratio against the peer-station median was about **1.05**. After the replacement, it was about **0.26**. The new anemometer is a different brand, so the logger may need a different setting. I would not apply a conversion until this is checked.

First, I would ask the technician to check the model number and the logger settings and take a photo of them. Then they should check that the cups spin freely and that the wiring is correct. I would also compare it with a reference anemometer at the same height. In the last part of the visit, they can save the settings and comparison results. The scale should only be changed if the reference check supports it.

My second choice would be **North Mesa School (S02)**. Its pressure reading changed after the pressure board was replaced, but it was not calibrated. I chose Riverbend first because checking the new anemometer and its logger setting may help us understand why the wind readings changed and whether those readings can be used again. North Mesa also needs a reference check, but I think the Riverbend visit has more value for the network right now.

## 2. The decision I am least sure about

The decision I am least sure about is the bright-hour temperature exclusion at **Foothills Community Garden (S04)**. The maintenance notes say that the post and fence near the temperature shield were painted on 15 March. After that, the garden temperature was about **1.8 °C higher than the peer stations during bright hours**. In darkness, the difference was around **-0.2 °C**.

This makes me think that sunlight may be heating the shield or that its exposure has changed. But it does not prove that the readings are wrong. The garden could also be warmer than the other locations during the day. I would keep this decision as uncertain and leave the affected bright-hour readings out for now. The best way to check it would be to place a calibrated, aspirated reference thermometer beside the station for a clear day and compare the readings.

## 3. Where the AI was wrong

During the initial analysis, ChatGPT described 6,048 as "expected readings per station". This was not exactly correct. 6,048 is the number of ten-minute records for one station over 42 days, not the total number of weather values.

Each record contains seven weather columns, so the expected total across all eight stations is 8 × 6,048 × 7 = 338,688 values. I noticed this when checking the timestamp records and the number of weather columns against the total used in the report.

I corrected the distinction and used 338,688 as the expected number of weather values for the network. This also showed me why I should check the calculations against the actual CSV structure instead of directly trusting an AI-generated summary.

## 4. If this had to run on 500 stations

For 500 stations, I would first group stations by nearby location and elevation before comparing their readings. I would automate checks that are clear, like missing timestamps, duplicate rows, invalid values, GPS checksum errors and sensors that stay on exactly the same value for too long. I would also group repeated flags together so one station does not create hundreds of separate alerts for the same problem.

I would not compare every station with one network-wide average because weather and station conditions can be different. I would also not let the program automatically change a sensor's calibration, apply a wind conversion, change the official station location or remove unusual weather just because it is different from nearby stations. Those decisions need stronger evidence and a person to review them.

## 5. By hand: approximate solar noon at S04

S04 is at about **105.146° W**. The Earth turns 15° in one hour, so the longitude difference is:

`105.146 ÷ 15 = 7.01 hours`, which is about **7 hours and 1 minute**.

Around 20 March, the equation of time is about **-8 minutes**. This means solar noon is roughly 8 minutes later than the longitude-only estimate. So:

`12:00 UTC + 7 hours 1 minute + 8 minutes = about 19:09 UTC`.

So the Sun should be highest at S04 at around **19:09 UTC** on 20 March 2025. This is only an estimate. It is useful for checking roughly when the sunlight readings should reach their highest point and for spotting a possible timing issue in the station data.
