JS
3m ago
/* Only this file needs changing.
 *
 * EASY WAY: one line for each video. In Google Drive: Share > Anyone with the link > Copy link.
 * Paste the link between the quotes, and write the name to show on the wall.
 */
const VIDEOS = [
  // { link: 'https://drive.google.com/file/d/xxxxxxxx/view', name: 'തിരുമുടി നിവരൽ' },
];
 
/* AUTOMATIC WAY: fill in both lines, and every video put in the Drive folder appears by itself.
 * FOLDER is the folder's link (shared as "Anyone with the link").
 * KEY is a Google Drive API key, limited to the Drive API and to https://eramam-muchilot-videos.github.io/*
 */
const FOLDER = 'https://drive.google.com/drive/folders/1hx_0tiCUIgxNcpuLgc2B7dQgC8YJoXa5';
const KEY = '';
 

I have google drive ane from that drive I will upload video then i want to make qr code ,if i scan it should open a small video wall i want make also I want to deploy this i some free space without expiring it ca you make it or it is possible or not also it is for eramam muchilot so some wall you can make

20m ago

First I'll check how the current website is hosted. If it can, the wall will go under eramammuchilot.in, otherwise on a free host that doesn't expire. Then I'll design the wall.

20m ago

that qr code is static it should not expire

19m ago
Working in /Users/rijinkv/Eramam-muchilot-app

can you build this i will host it in git or bitbucket for free

18m ago
16m ago

Check the current website, hosting and Google Drive options

Build the video wall page

Pack it for free GitHub hosting

Make the QR code and an A4 poster

Test on phone size with sample videos

Yes, it's possible, and I've built it. The video wall, the QR code and an A4 poster are attached. The phone picture uses sample photos and names. I haven't tested it with a real Drive video yet.

Add videos

In Google Drive, set each video to "Anyone with the link" and copy its link.
Paste the link and a name into settings.js on GitHub. New videos never need a new QR code.

Before you print

QR expiry: The QR code is static and has no expiry date. It works as long as the repository stays online under the same name.
Festival crowds: Google Drive can block a video for a while if too many people watch it. YouTube is safer for the most popular ones, and I can add YouTube support.

Edited: removed the setup steps for the rimju address, because the repository is under another account. The new QR code is in my next message.

zip

video-wall-website.zip

16m ago

https://github.com/eramam-muchilot-videos/eramam-muchilot-videos

6m ago

Please turn on GitHub Pages, because the wall isn't opening online yet. Your 5 files are uploaded correctly.

Open Pages settings.
Under Branch, choose main and / (root), then press Save.
After a few minutes, open https://eramam-muchilot-videos.github.io/eramam-muchilot-videos/

Use the new QR code and poster attached here. If you downloaded the first ones, delete them, because they open the wrong address. The new ones are static and don't expire, but don't rename the GitHub account or repository. Scan once before you print.

Next, add your videos: the wall is still empty. Send me the Drive links with a name for each, and I'll write the settings.js text for you to paste. I can't edit your repository myself, because your connected rimju login doesn't have write access to it.

Optional: upload the new index.html over the old one, so WhatsApp shows the temple photo when you share the link.

pdf

qr-poster-A4.pdf

html

index.html

5m ago

https://drive.google.com/drive/folders/1hx_0tiCUIgxNcpuLgc2B7dQgC8YJoXa5?usp=drive_link

3m ago

Please make the Drive folder public. It asks for a Google sign-in now, so I can't see the videos and visitors couldn't either.

Open your folder and press Share.
Under General access, change Restricted to Anyone with the link, and keep it as Viewer. Anyone with the link can then see everything in the folder, so keep only the wall's videos there.
The wall page isn't opening yet either. In Pages settings, choose main and press Save.

Tell me when that's done. I'll try to read the video list and prepare settings.js for you to upload.

If you want new videos to appear by themselves, you need a free Google API key:

Turn on the Google Drive API. Create a project if it asks.
In Credentials, create an API key. Limit it to the Google Drive API and to the website https://eramam-muchilot-videos.github.io/*.
Upload the attached settings.js to GitHub, which already has your folder link. Then paste the key between the quotes on the KEY line there. Don't send me the key in chat.

After that, you only add videos to the folder and never touch GitHub again.

js

settings.js


