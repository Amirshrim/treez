// Measures a tree's height: the person counts steps from the trunk, then aims the phone at the base and at the top, twice.
// The backend calculates the height (height.py). Here we only collect the steps and the angles.
class Measure {
  // place: where the screens are drawn. save(readings, picture) sends them and returns { again } or { text }. done() is called at the end
  // guess: optional, { heights, save(height) }. Then whoever can't measure chooses a height by eye
  constructor(place, skipText, save, done, guess) { Object.assign(this, { place, skipText, save, done, guess }); this.tilts = []; }

  // measuring: false goes straight to choosing by eye
  start(measuring = true) {
    this.box = Object.assign(document.createElement('div'), { className: 'overlay' });
    this.video = Object.assign(document.createElement('video'), { muted: true, playsInline: true });
    this.cross = Object.assign(document.createElement('div'), { className: 'cross', hidden: true });
    this.card = Object.assign(document.createElement('div'), { className: 'card' });
    this.card.setAttribute('aria-live', 'polite');
    this.box.append(this.video, this.cross, this.card);
    this.place.append(this.box);
    if (measuring) this.askIfClear(); else this.skip();
  }

  skip() {
    if (!this.guess) { this.close(); return; }
    this.draw('About how tall is the tree?', 'Your best guess is enough.', [
      ...Object.entries(this.guess.heights).map(([height, like]) => [`${height}, ${like}`, () => this.saveGuess(height)]),
      ['I don’t know', () => this.close()],
    ]);
  }

  async saveGuess(height) {
    if (await this.guess.save(height)) this.close();
    else this.draw('That didn’t work', 'We couldn’t save it.', [['Try again', () => this.saveGuess(height)], ['Continue without it', () => this.close()]]);
  }

  // Draws one card. buttons: [text, what it does], the first one is the main one
  draw(title, text, buttons, extra) {
    const make = (tag, content) => Object.assign(document.createElement(tag), { textContent: content });
    this.card.replaceChildren(make('h2', title), ...(Array.isArray(text) ? [make('ul', '')] : text ? [make('p', text)] : []), ...(extra ? [extra] : []));
    if (Array.isArray(text)) this.card.children[1].append(...text.map((line) => make('li', line)));
    buttons.forEach(([label, act], i) => { const b = make('button', label); b.className = i && i === buttons.length - 1 ? 'plain' : ''; b.onclick = act; this.card.append(b); });
    this.cross.hidden = !title.startsWith('Aim');
  }

  askIfClear() {
    this.draw('How tall is it?', ['No wires near the tree', 'It stands straight, with no loose or broken branches', 'You can walk away from it on clear, flat ground'], [
      ['All true, measure it', () => this.open()],
      [this.skipText, () => this.skip()],
    ]);
  }

  // The tap that got us here lets Safari ask for the tilt sensor. It must come first, before the camera
  async open() {
    try {
      if (window.DeviceOrientationEvent?.requestPermission && (await DeviceOrientationEvent.requestPermission()) !== 'granted') throw new Error('no sensor');
      this.listener = (e) => {
        if (e.beta === null) return;
        const rad = Math.PI / 180;
        // How far the back camera points above the horizon, however the phone is turned
        this.tilts.push([performance.now(), Math.asin(-Math.cos(e.beta * rad) * Math.cos(e.gamma * rad)) / rad]);
        if (this.tilts.length > 200) this.tilts.shift();
      };
      addEventListener('deviceorientation', this.listener);
      this.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } } });
      this.video.srcObject = this.stream; await this.video.play();
      if (!this.tilts.length) await new Promise((ready) => setTimeout(ready, 1000));
      if (!this.tilts.length) throw new Error('no sensor');
    } catch {
      this.draw('This device can’t measure', 'It needs a phone, with the camera and the motion sensor allowed.', [['Continue', () => this.skip()]]);
      return;
    }
    this.walk();
  }

  walk(why) {
    this.readings = [];
    const steps = Object.assign(document.createElement('div'), { className: 'steps' });
    const count = Object.assign(document.createElement('input'), { type: 'number', inputMode: 'numeric', min: 5, max: 200, value: 20 });
    count.setAttribute('aria-label', 'Steps');
    const button = (text, label, add) => { const b = Object.assign(document.createElement('button'), { textContent: text, type: 'button' }); b.setAttribute('aria-label', label); b.onclick = () => (count.value = Math.min(200, Math.max(5, Number(count.value) + add))); return b; };
    steps.append(button('−', 'One step less', -1), count, button('+', 'One step more', 1));
    this.draw('Count your steps', `${why ? `${why} ` : ''}Start at the trunk. Walk away, facing forward, with the phone down. Stop when you can see the base and the top, then turn around.`, [
      ['I stopped here', () => { if (count.value >= 5 && count.value <= 200) this.aim(Math.round(count.value)); }],
      [this.skipText, () => this.skip()],
    ], steps);
  }

  aim(steps) {
    let base;
    this.draw('Aim at the base', 'Put the circle where the trunk meets the ground. Hold still, then tap.', [['This is the base', () => {
      base = this.tilt();
      this.draw('Aim at the top', 'Now the highest leaves. Hold still, then tap.', [['This is the top', () => {
        this.readings.push({ steps, base, top: this.tilt() });
        if (this.readings.length === 1) { this.picture = this.takePicture(); this.again(steps); } else this.finish();
      }]]);
    }]]);
  }

  again(steps) {
    this.draw('Once more, to be sure', 'Turn around, walk 5 more steps away with the phone down, and turn back.', [
      ['I took 5 more steps', () => this.aim(steps + 5)],
      ['No room, measure from here again', () => this.aim(steps)],
    ]);
  }

  async finish() {
    this.draw('Calculating…', '', []);
    const answer = await this.save(this.readings, this.picture).catch(() => null);
    if (!answer) this.draw('That didn’t work', 'We couldn’t reach the server.', [['Try again', () => this.finish()], [this.skipText, () => this.skip()]]);
    else if (answer.again) this.walk(answer.again);
    else this.draw(answer.text, 'Measured twice. Steps are not a tape measure, so this is a range.', [['Continue', () => this.close()]]);
  }

  // The middle of the last half second, without the moment of the tap itself, because a tap shakes the phone
  tilt() {
    const now = performance.now(), last = this.tilts.filter(([time]) => time > now - 700 && time < now - 100).map(([, angle]) => angle).sort((a, b) => a - b);
    return last.length ? last[last.length >> 1] : this.tilts.at(-1)[1];
  }

  takePicture() {
    const canvas = document.createElement('canvas'), side = Math.min(this.video.videoWidth, this.video.videoHeight);
    canvas.width = canvas.height = 320;
    canvas.getContext('2d').drawImage(this.video, (this.video.videoWidth - side) / 2, (this.video.videoHeight - side) / 2, side, side, 0, 0, 320, 320);
    return canvas.toDataURL('image/jpeg', 0.8);
  }

  close() {
    removeEventListener('deviceorientation', this.listener);
    this.stream?.getTracks().forEach((track) => track.stop());
    this.box.remove();
    this.done();
  }
}
