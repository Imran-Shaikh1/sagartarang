const inquiryRoomImages = {
  "Garden Facing": [
    "assets/optimized/Room Images/Garden Facing/IMG_9490.webp",
    "assets/optimized/Room Images/Garden Facing/IMG_9491.webp",
    "assets/optimized/Room Images/Garden Facing/IMG_9492.webp",
    "assets/optimized/GALLERY/ROOM IMAGES/Garden Facing/Bathroom-2.webp"
  ],
  "AC Double Bed Room": [
    "assets/optimized/Room Images/Ac Double Bed/IMG_9698.webp",
    "assets/optimized/Room Images/Ac Double Bed/IMG_9696.webp",
    "assets/optimized/Room Images/Ac Double Bed/IMG_9693.webp",
    "assets/optimized/Room Images/Ac Double Bed/IMG_9694.webp",
    "assets/optimized/Room Images/Ac Double Bed/IMG_9695.webp",
    "assets/optimized/Room Images/Ac Double Bed/IMG_9697.webp",
    "assets/optimized/Room Images/Ac Double Bed/IMG_9699.webp",
    "assets/optimized/GALLERY/ROOM IMAGES/Super deluxe/Bathroom-1.webp",
    "assets/optimized/GALLERY/ROOM IMAGES/Super deluxe/Bathroom-2.webp"
  ],
  "Executive Deluxe": [
    "assets/optimized/Room Images/Executive Deluxe/1.webp",
    "assets/optimized/Room Images/Executive Deluxe/2.webp",
    "assets/optimized/Room Images/Executive Deluxe/3.webp",
    "assets/optimized/Room Images/Executive Deluxe/4.webp",
    "assets/optimized/Room Images/Executive Deluxe/5.webp",
    "assets/optimized/GALLERY/ROOM IMAGES/Executive Deluxe/Bathroom-1.webp",
    "assets/optimized/GALLERY/ROOM IMAGES/Executive Deluxe/Bathroom-2.webp"
  ],
  "Super Deluxe": [
    "assets/optimized/Room Images/Super deluxe website/1.webp",
    "assets/optimized/Room Images/Super deluxe website/2.webp",
    "assets/optimized/Room Images/Super deluxe website/3.webp",
    "assets/optimized/Room Images/Super deluxe website/4.webp",
    "assets/optimized/Room Images/Super deluxe website/5.webp",
    "assets/optimized/GALLERY/ROOM IMAGES/Super deluxe website/Bathroom-1.webp"
  ],
  "Sea Side Deluxe": [
    "assets/optimized/Room Images/Sea side Deluxe/1.webp",
    "assets/optimized/Room Images/Sea side Deluxe/2.webp",
    "assets/optimized/GALLERY/ROOM IMAGES/Sea side Deluxe/Bathroom-1.webp"
  ]
};

const inquiryDialog = document.getElementById('inquiryDialog');
const resultDialog = document.getElementById('inquiryResult');
const inquiryForm = document.getElementById('inquiryForm');
const sendButton = document.getElementById('sendInquiry');
const photo = document.getElementById('inquiryPhoto');
const dots = document.getElementById('photoDots');
const checkIn = document.getElementById('inquiryCheckIn');
const checkOut = document.getElementById('inquiryCheckOut');
let selectedRoom = '';
let photoIndex = 0;
let submitting = false;

function localDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

function updateDates() {
  const today = new Date();
  checkIn.min = localDate(today);
  const earliest = checkIn.value ? new Date(`${checkIn.value}T12:00:00`) : today;
  earliest.setDate(earliest.getDate() + 1);
  checkOut.min = localDate(earliest);
  if (checkOut.value && checkOut.value < checkOut.min) checkOut.value = '';
  if (checkOut._flatpickr) checkOut._flatpickr.set('minDate', checkOut.min);
}

if (typeof flatpickr === 'function') {
  flatpickr(checkIn, { dateFormat: 'Y-m-d', minDate: 'today', static: true });
  flatpickr(checkOut, { dateFormat: 'Y-m-d', minDate: 'tomorrow', static: true });
}

function showPhoto(index) {
  const images = inquiryRoomImages[selectedRoom];
  if (!images || !images.length) return;
  photoIndex = (index + images.length) % images.length;
  photo.src = images[photoIndex];
  photo.alt = `${selectedRoom}, photo ${photoIndex + 1}`;
  Array.from(dots.children).forEach((dot, i) => {
    dot.classList.toggle('active', i === photoIndex);
    dot.setAttribute('aria-current', i === photoIndex ? 'true' : 'false');
  });
}

document.querySelectorAll('.inquiry-trigger').forEach(button => {
  button.addEventListener('click', () => {
    selectedRoom = button.dataset.room;
    if (!inquiryRoomImages[selectedRoom]) return;
    inquiryForm.reset();
    if (checkIn._flatpickr) checkIn._flatpickr.clear();
    if (checkOut._flatpickr) checkOut._flatpickr.clear();
    document.getElementById('inquiryRoom').textContent = `Room: ${selectedRoom}`;
    dots.replaceChildren();
    inquiryRoomImages[selectedRoom].forEach((_, index) => {
      const dot = document.createElement('button');
      dot.type = 'button';
      dot.className = 'carousel-dot';
      dot.setAttribute('aria-label', `Show photo ${index + 1}`);
      dot.addEventListener('click', () => showPhoto(index));
      dots.appendChild(dot);
    });
    showPhoto(0);
    updateDates();
    inquiryDialog.showModal();
  });
});

document.getElementById('previousPhoto').addEventListener('click', () => showPhoto(photoIndex - 1));
document.getElementById('nextPhoto').addEventListener('click', () => showPhoto(photoIndex + 1));
document.getElementById('closeInquiry').addEventListener('click', () => {
  if (!submitting) inquiryDialog.close();
});
inquiryDialog.addEventListener('cancel', event => {
  if (submitting) event.preventDefault();
});
inquiryDialog.addEventListener('click', event => {
  if (event.target === inquiryDialog && !submitting) inquiryDialog.close();
});
checkIn.addEventListener('change', updateDates);
document.getElementById('closeResult').addEventListener('click', () => resultDialog.close());

function showResult(success) {
  document.getElementById('resultTitle').textContent = success ? 'Thank You!' : 'Unable to Submit Enquiry';
  const subtitle = document.getElementById('resultSubtitle');
  subtitle.hidden = !success;
  subtitle.textContent = success ? 'Your Enquiry Has Been Submitted Successfully.' : '';
  document.getElementById('resultMessage').textContent = success
    ? 'Thank you for contacting Sagar Tarang Beach Resort. We have received your enquiry and our team will contact you shortly.'
    : 'Something went wrong. Please try again or contact us using the Call or WhatsApp buttons at the bottom-right.';
  resultDialog.showModal();
}

inquiryForm.addEventListener('submit', async event => {
  event.preventDefault();
  if (submitting || !inquiryForm.reportValidity()) return;
  if (checkOut.value <= checkIn.value) return;
  const data = Object.fromEntries(new FormData(inquiryForm).entries());
  data.room = selectedRoom;
  submitting = true;
  sendButton.disabled = true;
  sendButton.textContent = 'Sending...';
  try {
    const response = await fetch('/api/inquiry', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok || !result.success) throw new Error('Submission failed');
    inquiryDialog.close();
    showResult(true);
  } catch (_) {
    showResult(false);
  } finally {
    submitting = false;
    sendButton.disabled = false;
    sendButton.textContent = 'Send Inquiry';
  }
});
