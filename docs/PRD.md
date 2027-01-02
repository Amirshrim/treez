# treez, PRD version 1

T1 is the solo owner in Ohio, T2 the owner of an 8-person company in North Carolina; the numbers are timestamps. Anything beyond the evidence is marked *(assumption)*.

## 1. The problem and the user

**The pain: #12, free quotes that go nowhere.** The owner drives out before he knows what the job is. "I'd say one out of three I drive to is a waste." (T1 01:41) T2 says leads from Angi were "a lot of driving for nothing" (04:47).

**The user: whoever gives the price.** At T1 that is the owner, at T2 it is Marcus, the salesman, with eight bids a day (T2 02:26). He opens treez on his phone, and his customer films the yard for him *(assumption)*. He doesn't have to drive there first.

**treez does not replace the salespeople.** At the customer's house, Marcus or the owner just films, with no guide. T2 wants Marcus "to have to answer those questions before he gives a number." (06:39)

**What it costs**

- The evenings (#4). T1 missed a lot of his kids' games "doing bids at seven at night" (09:38).
- The surprises (#1). T1 bid a red oak at $2,800 that should have been $4,500 (02:56, 03:44). At T2, three of the last ten big removals lost money, one after Marcus bid it without the crane (01:36).
- The arguments (#17). Three times this year a customer disputed what was included: "I thought that included the stump." (T1 05:23, 05:42) The quote treez sends says it.
- The brief. Pain #12 came up in 8 owner episodes, underbidding (#1) in 35. We chose the smaller one because T1, asked what he would change about how he bids, first said "I'd stop driving to the tire kickers." (07:50)

**Both owners gave up pricing removals from photos.** T1 bid one from a kitchen-window picture and found a power line "you couldn't see in the photo" (08:49). T2 had "Two bad ones in a month. You can't see the base, you can't see the lines, you can't see the slope." (05:11) T1 would use photos for "screening" (08:49), T2 "to decide if it's worth the drive" (05:11).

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
| **1. A page for the customer.** Anyone can sign in or create a user, with no doubles. A code by email opens the lobby | "The ones I lose, I don't know I lost them" (T1 01:15). The page and the user: *assumption* |
| **2. A guided film.** Voice and screen say what to show: wires, base, trunk, gate, way out | "gate, drag, what's under it, can you see the whole trunk" (T1 07:50). That guidance fixes it: *assumption* |
| **3. A checked list, a score and a price range.** What isn't clear stays open | "People want it right then" (T1 02:39); the power line nobody saw (T1 08:49). Points and range: *assumption* |
| **4. Two questions a camera can't answer:** the stump and the wood | "I thought that included the stump" (T1 05:23); "Wood is the problem." (T1 07:04) |
| **5. A business user for the owner**: quotes received and a button to film. He approves, changes, or calls to set a visit | "is this a 500-dollar job or a 5,000-dollar job, before I drive out" (T1 08:49). A price from a film: *assumption* |
| **6. Filming on a visit.** The salesman just films. An agent checks it against our table and asks only what's missing | "in the driveway, in under two minutes" (T2 07:29). That one plain film is fast enough: *assumption* |

| Won't have | Why |
|---|---|
| A quote the owner didn't approve | Photos burned both owners (T1 08:49, T2 05:11) |
| The words "no wires" | The app can only say it didn't see any |
| Booking, invoices, Android | T2 won't replace Jobber (07:29). We start on one iPhone |
| More tools for the salespeople | In the next version. treez does not replace them |

## 4. The core workflow

1. The customer opens the landing page and signs in with an email, or creates a user with a name, address and phone.
2. He picks the guided film and gets a code by email. The lobby says: hold the phone up, listen, stay clear and zoom.
3. The camera opens. A live model sees the film and talks. It knows which answers our table still needs: wires, what's under it, the trunk, how long and steep the way out is, and if a truck fits through.
4. A second model picks one answer from the table for each item, and code refuses anything that isn't listed. An unsure answer gives half the points and is saved as "Not sure".
5. If something isn't shown within 20 seconds, the guide moves on, tries once more later, then leaves it open. It also asks about the stump and the wood. The app says how much it has, such as 80%. Then the customer measures the height by counted steps and the phone's tilt, if no wires were seen and the trunk looks sound. Code calculates it. Otherwise the customer taps one of four heights by eye.
6. The answers fill the same table as in Second Look. Code calculates the price, not the model: size sets the starting hours, each risky or open answer can add more, and the total is multiplied by the owner's hourly rate *(assumption)*.
7. The customer sees a price range, like $2,000 to $4,000, as an estimate the owner confirms. Open answers set both ends. A guessed height is marked as a guess, and the owner still decides it. For a small tree the range leaves out a crane, and says so. With no height it covers all heights. No range if the job is unknown or the top is over triple the bottom.
8. When a film is finished, the owner's business user gets the suggested price and what it is based on. He watches the film with the notes, answers the crane question and clears the wires himself. Until then there is no final price.
9. He approves the price, changes it, or calls the customer to set a visit. An approved quote is emailed automatically. On a visit, he or his salesman taps a button on the same page and just films. An agent checks the film against our table and asks what is missing before a price. If it fails, he records by voice into the same table.

**The oak as an example.** treez asks for the gate and for the ground from the tree to the gate, so the long sloped drag is on the list. It would not have found the cavity, 30 feet up, that "you couldn't see from the ground" (T1 02:56). At best, one of two.

**When the model fails,** the answers so far are saved and the film stays on the phone. One answer is enough to send it.

**Safety.** The guide is told never to send anyone near wires, under branches or backwards. Its word check can miss some.

**Many companies, one treez.** A customer has one user, can ask several companies and sees all the quotes in one list. Each company sees only what was sent to it. The AI has a daily limit per film and per company.

**Built and planned.** All of this is built and ran in a browser without real models. An earlier one ran with them on a test video. Not tested yet: a visit's film with the real model, height on a real iPhone or a known tree, and real emails.

**What the first test showed.** We ran two OpenAI models on 30 real photos and 12 pictures from a walk around one tree. Both found all 12 sets of wires, a small sample. Neither passed every limit we set in advance: the live one wrongly said the whole tree was in view in all 12 walk pictures. So the owner checks the film. We also filmed office plants on our own iPhone, with an earlier version, and it worked. Not tested yet: a real tree on a phone, thin wires in leaves, or any real customer.

## 5. Price and the first ten customers

**$30 a month for the owner, free for his customer** *(assumption)*. Neither owner was asked what a saved drive is worth. T1 won't pay "100 a month for another app" (08:23). T2's "couple hundred a month" was for stopping bad removals (07:55).

**The first ten** *(assumption)*. We start with the two owners from the calls. A company signs up by itself with its own rates and gets its link. The first month is free; for now the payment after it is a test without real money. T2's condition: "show me it working on our jobs first" (07:55). So for a month the owner sends each new removal to the page and still drives out before he approves. We compare the film and its price with what he finds, then ask for an introduction to the next owner.

## 6. How we would know it works

- Result: the share of drives that are a waste. The starting point is T1's one in three (01:41).
- Use: the share of customers with a code who finish the film. We have no starting number.
- Safety check: how often the owner finds a wire or a slope that the film missed.

**Main risk: the film misses something.** Photos burned both owners (T1 08:49, T2 05:11), and here the owner can approve without a visit. So he clears the wires himself, and no quote goes out until he approves. The range is a risk: "you can't go back to the customer, you said a number." (T1 03:44) And a customer "getting five quotes" (T1 01:41) may not bother to film.
