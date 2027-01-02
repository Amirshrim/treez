// The live call. It also keeps the video for the owner. Camera and sound go straight to OpenAI's live model over WebRTC.
// The backend sets it up and sends us what to show: captions, details that were found, and the next item.
const MAX_ALONE = 180_000; // milliseconds of a film without the guide, as long as a call
class LiveCall {
  // onMessage gets the backend's messages, onEnd is called once when the call is over
  constructor(onMessage, onEnd) { this.onMessage = onMessage; this.onEnd = onEnd; }

  // Must start from a tap: that lets the phone play the voice and ask for the camera
  // Without a key, the backend plays a saved call, and we show its film instead of the camera
  async start(language, video, voice, example) {
    if (example) {
      video.src = 'example.mp4';
      await video.play();
      this.video = Promise.resolve(null); // the backend already has this film
      this.recordingSince = performance.now();
      this.connect(language, '');
      return;
    }
    voice.play().catch(() => {});
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } },
      audio: { echoCancellation: true, noiseSuppression: true },
    });
    video.srcObject = this.stream;
    video.play().catch(() => {});
    this.record();

    this.peer = new RTCPeerConnection();
    this.peer.ontrack = (e) => { voice.srcObject = e.streams[0] || new MediaStream([e.track]); voice.play().catch(() => {}); };
    this.peer.onconnectionstatechange = () => { if (this.peer.connectionState === 'failed') this.lost(); };
    for (const track of this.stream.getTracks()) this.peer.addTrack(track, this.stream);
    this.peer.createDataChannel('oai-events');
    await this.peer.setLocalDescription(await this.peer.createOffer());
    await this.addressesReady();
    this.connect(language, this.peer.localDescription.sdp);
  }

  connect(language, offer) {
    this.backend = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/call`);
    this.backend.onopen = () => this.backend.send(JSON.stringify({ language, offer }));
    this.backend.onclose = () => this.lost();
    this.backend.onmessage = async (e) => {
      if (this.over) return;
      const message = JSON.parse(e.data);
      if (message.problem) this.stop(message.problem);
      else if (message.ended) this.stop();
      else if (message.alone) { this.alone = true; setTimeout(() => this.stop(), MAX_ALONE); this.onMessage(message); }
      else if (message.answer) {
        try { await this.peer.setRemoteDescription({ type: 'answer', sdp: message.answer }); } catch { this.stop('The call could not start.'); }
      } else this.onMessage(message);
    };
  }

  // Without the guide, the film doesn't need the connection
  lost() { if (!this.alone) this.stop('The connection was lost.'); }

  // this.video becomes the finished film once the call stops. iPhones record mp4, Chrome records webm
  record() {
    if (!window.MediaRecorder) { this.video = Promise.resolve(null); return; }
    const parts = [];
    this.recorder = new MediaRecorder(this.stream, { videoBitsPerSecond: 1_500_000 });
    this.recorder.ondataavailable = (e) => parts.push(e.data);
    this.video = new Promise((done) => (this.recorder.onstop = () => done(new Blob(parts, { type: this.recorder.mimeType }))));
    this.recorder.start(1000);
    this.recordingSince = performance.now();
  }

  // The offer must list the phone's network addresses; two seconds are enough to find them
  addressesReady() {
    return new Promise((done) => {
      const check = () => { if (this.peer.iceGatheringState === 'complete') done(); };
      this.peer.onicegatheringstatechange = check; check(); setTimeout(done, 2000);
    });
  }

  sendPicture(id, picture) { if (picture && this.backend?.readyState === WebSocket.OPEN) this.backend.send(JSON.stringify({ id, picture, second: (performance.now() - this.recordingSince) / 1000 })); }

  mute(on) { this.stream?.getAudioTracks().forEach((track) => (track.enabled = !on)); }

  stop(problem) {
    if (this.over) return;
    this.over = true;
    if (this.recorder?.state === 'recording') this.recorder.stop();
    this.stream?.getTracks().forEach((track) => track.stop());
    // Tell the backend first, so it can end the call properly before the line drops
    const online = this.backend?.readyState === WebSocket.OPEN;
    if (online) this.backend.send('{}');
    setTimeout(() => { this.peer?.close(); this.backend?.close(); }, online ? 1500 : 0);
    this.onEnd(problem);
  }
}
