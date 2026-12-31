# treez, PRD version 1

T1 is the solo owner in Ohio, T2 the owner of an 8-person company in North Carolina; the numbers are timestamps. Anything beyond the evidence is marked *(assumption)*.

## 1. The problem and the user

**The pain: #12, free quotes that go nowhere.** The owner drives out before he knows what the job is. "I'd say one out of three I drive to is a waste." (T1 01:41) T2 says leads from Angi were "a lot of driving for nothing" (04:47).

**The user: whoever gives the price.** At T1 that is the owner, at T2 it is Marcus, the salesman, with eight bids a day (T2 02:26). He opens treez on his phone, and his customer films the yard for him *(assumption)*. He doesn't have to drive there first.

**What it costs**

- The evenings (#4). T1 bids after work and some nights "it's four bids" (01:41). He missed a lot of his kids' games "doing bids at seven at night" (09:38).
- The surprises (#1). T1 bid a red oak at $2,800 that should have been $4,500. He missed a 150-foot drag with a slope and a hidden cavity (02:56, 03:44).
- The arguments (#17). Three times this year a customer disputed what was included: "I thought that included the stump." (T1 05:23, 05:42) The quote treez sends says it.
- The brief. Pain #12 came up in 8 owner episodes, underbidding (#1) in 35. We chose the smaller one because T1, asked what he would change about how he bids, first said "I'd stop driving to the tire kickers." (07:50)

**Both owners gave up pricing removals from photos.** T1 bid one from a kitchen-window picture and found a power line "you couldn't see in the photo" (08:49). T2 had "Two bad ones in a month. You can't see the base, you can't see the lines, you can't see the slope." (05:11) But both see one use for photos, before the drive: T1 for "screening" (08:49), T2 "to decide if it's worth the drive" (05:11).

**Our bet** *(assumption)*: those photos failed because nobody told the customer what to film. treez does, so the owner can approve a price from the film. That goes further than either owner trusts today.

## 2. The product

**Name:** treez. **Promise:** *See the job before you drive.*

**Why use it next to Jobber, a spreadsheet or plain photos?**

- Jobber and T2's spreadsheet hold the job after someone has seen it (00:41). treez comes before that.
- With plain photos the customer picks the angle. treez asks for the base, the wires and the slope by name.
- A video call needs the owner free at that moment. T1 answers his phone up in the tree (00:35).
- The model only turns the film into answers. Our code checks each answer and calculates the price, so it can be tested.
- The brief knows one emerging tool here, and one risk: photos hide defects (#12). We have not tested the tool.
- The table and price code come from Second Look, our first version, where the owner records the job by voice.

## 3. Requirements

| Must have | Evidence |
|---|---|
| **1. A page to ask for a quote.** Anyone can open it. Details join a customer list with no doubles, and a private link opens the lobby | "The ones I lose, I don't know I lost them" (T1 01:15). The page and the link: *assumption* |
| **2. A guided film.** Voice and screen say where to stand and what to show: size, wires, what's around, trunk, gate, way out | "gate, drag, what's under it, can you see the whole trunk" (T1 07:50); base, lines, slope (T2 05:11). That guidance fixes it: *assumption* |
| **3. A checked list, a score and a price range.** What isn't clear stays open | "People want it right then" (T1 02:39); the power line nobody saw (T1 08:49). Points and range: *assumption* |
| **4. Two questions a camera can't answer:** the stump and the wood | "I thought that included the stump" (T1 05:23); "Wood is the problem." (T1 07:04) |
| **5. A page for the owner** with the films and quotes that wait for him, and a price from our table. He approves or changes it, and the quote is emailed | "is this a 500-dollar job or a 5,000-dollar job, before I drive out" (T1 08:49). "If it was one tap I'd do it." (T1 06:08) A price from a film: *assumption* |

| Won't have | Why |
|---|---|
| A quote the owner didn't approve | Photos burned both owners (T1 08:49, T2 05:11) |
| The words "no wires" | The app can only say it didn't see any |
| Booking, invoices | T2 won't replace Jobber (07:29) |
| Android | First we prove the camera works, on one iPhone |

## 4. The core workflow

1. Anyone who wants a quote opens the landing page and enters a name, address, phone and email.
2. The details go into the customer database. If the email is already there, the job joins the same customer.
3. A private link opens the lobby in the phone's browser, with a short guide: hold the phone up, listen, stay clear and zoom.
4. The camera opens. A live model sees the film and talks. It knows which answers our table still needs: tree size, wires, what's under it, the trunk, how long and steep the way out is, and if a truck fits through.
5. A second model picks one answer from the table for each item, and code refuses anything that isn't listed. An unsure answer gives half the points and is saved as "Not sure".
6. If something isn't shown within 20 seconds, the guide moves on, tries once more later, then leaves it open. It also asks about the stump and the wood. The app says how much it has, such as 80%.
7. The answers fill the same table as in Second Look. Code calculates the price, not the model: size sets the starting hours, each risky or open answer can add more, and the total is multiplied by the owner's hourly rate *(assumption)*.
8. The customer sees a price range, such as $2,000 to $4,000, as an estimate the owner has to confirm. Code sets both ends from the open answers, wires included. If the height is unknown, or the high end is over three times the low end, there is no range.
9. The owner's page lists the films and quotes that wait for him. He watches the film with the system's notes, answers the crane question and clears the wires himself. Until then there is no final price.
10. He approves or changes the price, and the quote is emailed automatically. He can still drive out first.

**The oak as an example.** treez asks for the gate and for the ground from the tree to the gate, so the long sloped drag is on the list. It would not have found the cavity, 30 feet up, that "you couldn't see from the ground" (T1 02:56). At best, one of two.

**When the model fails,** the answers so far are saved and the film stays on the phone. One answer is enough to send it.

**Safety.** The guide is told never to send the customer toward wires, under branches or backwards. A word check corrects it aloud, but can miss some lines.

**Built and planned.** The flow is built. It ran once with the real models on a test video: 96 seconds, six of nine items, and a range of $3,300 to $5,800. The height was saved wrong, so the range was about $700 too high. Quotes are saved, not emailed, for now.

**What the first test showed.** We ran two OpenAI models on 30 real photos and 12 pictures from a walk around one tree. Both found all 12 sets of wires, a small sample. Neither passed every limit we set in advance: the live one wrongly said the whole tree was in view in all 12 walk pictures. That is why the owner checks the answers against the film. We also filmed office plants on our own iPhone, with an earlier version, and it worked. Not tested yet: a real tree on a phone, thin wires hidden in leaves, or any real customer.

## 5. Price and the first ten customers

**$30 a month for the owner, free for his customer** *(assumption)*. Neither owner was asked what a saved drive is worth. T1 won't pay "100 a month for another app" (08:23). T2's "couple hundred a month" was for stopping bad removals (07:55).

**The first ten** *(assumption)*. We start with the two owners from the calls. T2's condition: "show me it working on our jobs first" (07:55). So for a month the owner sends each new removal to the page and still drives out before he approves. We compare the film and its price with what he finds, then ask for an introduction to the next owner.

## 6. How we would know it works

- Result: the share of drives that are a waste. The starting point is T1's one in three (01:41).
- Use: the share of invited customers who finish the film. We have no starting number.
- Safety check: how often the owner finds a wire or a slope that the film missed.

**Main risk: the film misses something.** Both owners were burned by pricing removals from photos (T1 08:49, T2 05:11), and here the owner can approve without a visit. That is why open items come first, he clears the wires himself, and no quote goes out until he approves. The range is a risk too: "you can't go back to the customer, you said a number." (T1 03:44) So the app calls it an estimate that the owner confirms. A third risk: a customer "getting five quotes" (T1 01:41) may not bother to film.
