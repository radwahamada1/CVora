chrome.runtime.onMessage.addListener((msg) => {
  fetch('http://127.0.0.1:47821/v1/job', {method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-CVora-Token': 'spike-token-123'},
    body: JSON.stringify(msg)}).then(r => fetch('http://127.0.0.1:47821/v1/log?status=' + r.status, {headers: {'X-CVora-Token': 'spike-token-123'}}));
});
