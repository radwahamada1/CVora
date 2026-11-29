const title = document.querySelector('h1')?.textContent?.trim();
chrome.runtime.sendMessage({type: 'job', title, url: location.href});
