# Publish an iOS App Without a Mac

**From Windows to the App Store: a complete step-by-step guide**

Codemagic · App Store Connect · AdMob · In-App Purchase · TestFlight · App Review

Written from the real experience of publishing an app. Every step of putting a real app on the App Store from nothing but a Windows computer, with no Mac and no iPhone: the steps, the mistakes, and how they were fixed.

*Free sample: Chapter 1 · pickixo.com*

---

## About this edition

© 2026 Pickixo. All rights reserved. This page is a free sample of the paid book. Please don't republish it elsewhere.

**Disclaimer.** The information in this book is current as of October 2026. Apple, Google and other services can change their rules, prices and free limits at any time, so check the relevant official page before you act. This book does not guarantee that any app will be approved. It is not legal or tax advice.

Apple, App Store, iPhone, iPad, Xcode and TestFlight are trademarks of Apple Inc. Google and AdMob are trademarks of Google LLC. Claude is a trademark of Anthropic. Codemagic, GitHub, Kobiton, Appetize and other names belong to their respective owners. This book is not affiliated with or endorsed by any of these companies.

---

## Contents

- Chapter 1 — Getting started
- Chapter 2 — iOS apps without a Mac: how it works
- Chapter 3 — The Apple Developer account
- Chapter 4 — Preparing the project
- Chapter 5 — Setting up Codemagic
- Chapter 6 — App Store Connect
- Chapter 7 — AdMob and your website
- Chapter 8 — Store listing and screenshots
- Chapter 9 — TestFlight and testing without an iPhone
- Chapter 10 — Submitting for review
- Chapter 11 — Handling rejections
- Chapter 12 — After launch
- Chapter 13 — Shipping updates
- Chapter 14 — Maintenance and security
- Chapter 15 — Troubleshooting (Q&A)
- Chapter 16 — Building and publishing apps on your own with Claude
- Appendix A — Complete checklist
- Appendix B — Glossary
- Appendix C — Template files

---

## Chapter 1 — Getting started

### Who this book is for

This book is for people who want to build iPhone/iPad apps and publish them on the App Store, but who don't have a Mac, only a Windows computer. That is the situation of many developers in Bangladesh, India and beyond. A Mac is expensive, and almost every guide online assumes there's a MacBook on your desk.

Everything written here was done by hand while publishing a real app:

- **ArchiveX File Manager**: an iPhone/iPad app for opening ZIP, RAR and 7Z files.
- All the work was done from a Windows computer, with no Mac and no iPhone.
- The app has AdMob ads and a $4.99 "Remove Ads" In-App Purchase.
- Apple blocked it the first time ("2.1 Information Needed"). After getting past that, the app is now live on the App Store.

So this book covers not only "what to do" but also "where you get stuck and how to get out". The boxes marked 💡 are that real experience.

### What you'll be able to do after reading this book

1. Build an iOS app in the cloud without a Mac (Codemagic, with GitHub Actions as an alternative).
2. Set up your Apple Developer account, certificates, profiles and API key correctly.
3. Set up the app, price, countries, privacy, age rating and In-App Purchase in App Store Connect.
4. Add AdMob ads, the consent message and app-ads.txt correctly.
5. Test the app on a real iPhone without owning one, and record the video Apple asks for.
6. Submit to App Review, handle rejections, publish, and ship later updates.
7. Know what needs renewing every year so your app doesn't suddenly disappear.

### What this book doesn't teach

Teaching Swift/SwiftUI programming is not the subject of this book. It assumes you already have your app's code or can write it.

Nobody can guarantee that an app will be approved. This book improves your chances and saves you time.

### Map of the whole journey

ArchiveX's real timeline shows how long each part takes:

| Day | What happened |
|---|---|
| Day 1 | Planning, checking library licenses, code, first successful build on Codemagic |
| Day 2 | Apple Developer portal, App Store Connect, IAP, AdMob, website, screenshots, TestFlight, submitted for review |
| Day 2, night | Apple's reply: "2.1 Information Needed": they want a video from a real device |
| Day 3 | Recorded the video on a real cloud iPhone without owning an iPhone, sent the reply |
| Day 4 | "Update Review" → submitted again |
| ~Day 12 | Approved, live on the App Store |

Allow about 2 weeks for the whole process the first time. From your second app on it is much faster, because most of the account, bank, tax and CI setup only has to be done once.

### Cost breakdown

| Item | Cost | Note |
|---|---|---|
| Apple Developer Program | $99 / year | The only mandatory cost |
| Codemagic | Free | 500 Mac minutes a month on a personal account (as of October 2026) |
| GitHub (private repo) | Free | |
| AdMob | Free | Google takes its share from your earnings |
| Website/domain | $0 if you already have one | Needed anyway for the privacy policy and app-ads.txt |
| Testing on a real iPhone | Free trial | Kobiton (Chapter 9) |
| Apple's commission | 15–30% of sales | 15% in the Small Business Program |

> 💡 **Lesson:** The biggest cost isn't money, it's waiting time: bank/tax verification, review, account recovery. Start anything that involves waiting first.
