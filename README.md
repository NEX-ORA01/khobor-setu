# খবরসেতু — সেটআপ (১৫ মিনিট)

## ১. GitHub-এ তুলুন
1. github.com-এ **public** রিপো বানান (যেমন `khobor-setu`)।
2. এই ফোল্ডারের সব ফাইল (`.github` ফোল্ডারসহ) আপলোড করুন।
3. `app.js`-এর ওপরে `YOUR_GITHUB_USER` আর `YOUR_REPO` নিজের নামে বদলান।
4. রিপো → **Actions** ট্যাব → `update-news` → **Run workflow**। এতে `data` নামে নতুন ব্রাঞ্চ তৈরি হবে। এরপর প্রতি ~১৫ মিনিটে নিজে নিজে আপডেট হবে।

## ২. Cloudflare Pages
1. Workers & Pages → Create → Pages → Connect to Git → রিপো বাছুন।
2. Framework: None। Build command: খালি। Output directory: `/`।
3. Production branch: `main`।
4. **জরুরি:** Settings → Builds → Branch control-এ preview branches বন্ধ রাখুন। নইলে `data` ব্রাঞ্চের প্রতি আপডেটে বিল্ড হয়ে ফ্রি মাসিক বিল্ড লিমিট শেষ হবে।
5. Custom domains থেকে নিজের ডোমেইন যোগ করুন।

## ৩. কোন সাইটের RSS কাজ করছে দেখুন
Actions-এর লগে প্রতিটি সাইটের পাশে ✓ বা ✗ দেখাবে। ✗ হলে ওই সাইটের RSS লিংক (সাধারণত `/feed`, `/rss.xml`) খুঁজে `feeds.json`-এর `"rss"` ঘরে বসান। নতুন সাইট যোগ করতে `feeds.json`-এ একটা লাইন বাড়ান।
