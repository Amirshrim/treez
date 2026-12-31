// A visit: the owner or a salesperson films at the customer's house, without a guide. If the check of the film fails, they record their voice.
class Visit {
  // number: the job. example: true without an AI key. done() is called at the end, and the page then shows what is still open
  constructor(number, example, done) { Object.assign(this, { number, example, done }); }

  draw(title, text, buttons = []) {
    const make = (tag, content) => Object.assign(document.createElement(tag), { textContent: content });
    this.card.replaceChildren(make('h2', title), make('p', text));
    buttons.forEach(([label, act], i) => { const b = make('button', label); b.className = i ? 'plain' : ''; b.onclick = act; this.card.append(b); });
  }

  open() {
    this.box = Object.assign(document.createElement('div'), { className: 'overlay' });
    this.video = Object.assign(document.createElement('video'), { muted: true, playsInline: true });
    this.card = Object.assign(document.createElement('div'), { className: 'card' });
    this.card.setAttribute('aria-live', 'polite');
    this.box.append(this.video, this.card);
    document.body.append(this.box);
  }

  // ---------- The film ----------
  async film() {
    this.open();
    this.pictures = [];
    try {
      if (this.example) { this.video.src = 'example.mp4'; await this.video.play(); } // the saved answers belong to this film
      else {
        this.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } }, audio: true });
        this.video.srcObject = this.stream; await this.video.play();
        this.record(1_200_000); // two minutes stay under OpenAI's 25 MB for listening
      }
    } catch { this.draw('The camera did not open', 'Allow the camera and the microphone, then try again.', [['Close', () => this.close()]]); return; }
    this.start = performance.now();
    this.draw('0:00', 'Walk around the tree and say what you see: the height, wires, the trunk, the way out, a crane, the stump and the wood.', [['Done', () => this.check()]]);
    this.takePicture();
    this.timer = setInterval(() => {
      const seconds = Math.floor((performance.now() - this.start) / 1000);
      this.card.firstChild.textContent = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
      if (seconds && seconds % 3 === 0) this.takePicture();
      if (seconds >= 120) this.check();
    }, 1000);
  }

  async check() {
    clearInterval(this.timer);
    this.takePicture();
    this.video.pause();
    this.draw('Checking the film…', 'The agent compares it with your price table. This can take half a minute.');
    const film = await this.stop();
    if (film?.size) await fetch(`visits/${this.number}/film`, { method: 'PUT', headers: { 'Content-Type': film.type.split(';')[0] }, body: film }).catch(() => null);
    this.finish(await fetch(`visits/${this.number}/check`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pictures: this.pictures }) }).catch(() => null));
  }

  takePicture() {
    const { videoWidth: width, videoHeight: height } = this.video;
    if (!width || this.pictures.length >= 45) return;
    const canvas = document.createElement('canvas'), scale = 640 / Math.max(width, height);
    canvas.width = width * scale; canvas.height = height * scale;
    canvas.getContext('2d').drawImage(this.video, 0, 0, canvas.width, canvas.height);
    this.pictures.push({ picture: canvas.toDataURL('image/jpeg', 0.7), second: (performance.now() - this.start) / 1000 });
  }

  // ---------- The voice, when the agent can't check the film ----------
  async voice() {
    if (!this.box) this.open();
    try { this.stream = await navigator.mediaDevices.getUserMedia({ audio: true }); this.record(); }
    catch { this.draw('The microphone did not open', 'Allow it and try again, or answer on the page.', [['Answer on the page', () => this.close()]]); return; }
    this.draw('Listening…', 'Say the height, wires, what is under it, the trunk, the way out, who can get in, a crane, the stump and the wood.', [['Done', async () => {
      this.draw('Reading it…', 'We put your words into the price table.');
      const sound = await this.stop();
      this.finish(await fetch(`visits/${this.number}/voice`, { method: 'POST', headers: { 'Content-Type': sound.type.split(';')[0] }, body: sound }).catch(() => null), true);
    }]]);
  }

  async finish(reply, wasVoice) {
    if (reply?.ok) { this.close(); return; }
    const answer = await reply?.json().catch(() => null);
    const why = typeof answer?.detail === 'string' ? answer.detail : 'We couldn’t reach the server.';
    this.draw(wasVoice ? 'That didn’t work either' : 'The film wasn’t checked', `${why} ${wasVoice ? 'You can answer on the page.' : 'Record yourself instead, or answer on the page.'}`,
      [...(wasVoice ? [] : [['Record my voice', () => this.voice()]]), ['Answer on the page', () => this.close()]]);
  }

  // ---------- Recording ----------
  record(videoBitsPerSecond) {
    const parts = [];
    this.recorder = new MediaRecorder(this.stream, videoBitsPerSecond ? { videoBitsPerSecond } : {});
    this.recorder.ondataavailable = (e) => parts.push(e.data);
    this.recording = new Promise((done) => (this.recorder.onstop = () => done(new Blob(parts, { type: this.recorder.mimeType }))));
    this.recorder.start(1000);
  }

  async stop() {
    if (this.recorder?.state === 'recording') this.recorder.stop();
    const recording = await this.recording;
    this.stream?.getTracks().forEach((track) => track.stop());
    return recording;
  }

  close() {
    clearInterval(this.timer);
    this.stream?.getTracks().forEach((track) => track.stop());
    this.box.remove();
    this.done();
  }
}
