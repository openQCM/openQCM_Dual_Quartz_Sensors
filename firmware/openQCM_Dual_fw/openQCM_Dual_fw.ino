/*
  openQCM_Dual_fw versione 2.1 (openQCM TWIN)

  Changes from v2.0:
  - RGB status LED (pins 22/21/20), openQCM blue at startup; "#RGB r,g,b"
  - TEC regulation DISABLED at startup (MTD415T ENABLE high); "#TEC ON|OFF|?"
    The MTD415T stays powered, so its temperature is always readable.
  - TEC serial requests go through a single queue: periodic polls and PC
    commands can no longer read each other's replies. Tagged output lines:
      T<mK> temperature, I<mA> TEC current, E<bits> error register,
      S<0|1> STATUS pin, R<cmd>=<reply> reply to a forwarded command


  Optimized firmware for dual-channel Quartz Crystal Microbalance (QCM) system.

  Changes from v1.0:
  - Non-blocking main loop: no delay() calls, frequency data is never missed
  - Atomic reading of count_output[] with interrupt guard (fixes race condition)
  - Fixed double newline in TEC "Te?" command
  - Fixed tone not stopping when diff == 0
  - Non-blocking TEC serial communication (state machine)
  - Non-blocking PC command handling
  - Replaced Arduino String with static char buffers (no heap fragmentation)
  - Removed unused MULT_FACTOR

  Hardware platform: Teensy 4.0
  Timer configuration:
  - QuadTimer4_1 (Pin 6  - B0_10, ALT1)  -> channel 0 = QCM1, sensor
                                            (PCB silkscreen "REF IN")
  - QuadTimer4_2 (Pin 9  - B0_11, ALT1)  -> channel 1 = QCM2, reference
                                            (PCB silkscreen "SENS IN")
  Channel names follow the case labels (QCM1/QCM2), which are crossed with
  the PCB silkscreen. The reference crystal must have the higher frequency.
  Serial line: F<QCM1>,<QCM2>,<QCM2-QCM1>. The GUI computes
  dF = QCM1 - QCM2 itself; the firmware diff only drives the TTL output.

  Based on FreqCountMany by Paul Stoffregen (PJRC)
  https://github.com/PaulStoffregen/FreqCountMany
  https://forum.pjrc.com/threads/71193-Teensy-4-Measuring-multiple-frequencies

  version: 2.1
  date: 2026-12-10
  author: Marco Mauro (openQCM Team)
*/

#include <IntervalTimer.h>
#include "src/Adafruit_MCP9808.h"

// ============================================================================
// Configuration
// ============================================================================

// QCM Frequency Measurement
#define GATE_INTERVAL   2000    // microseconds for each gate interval
#define GATE_ACCUM      500     // number of intervals to accumulate (total = 1s)
#define OUTPUT_PIN      23      // TTL output for frequency difference
#define PWM_COOL_FAN    7       // Fan PWM control pin
#define RPM_COOL_FAN    12      // Fan RPM sense pin

// TEC Control
#define MTD415T_TIME_SEC_STARTUP  1000
#define STATUS_TEC        10
#define CTRL_SWITCH_PIN   11
#define ENABLE_PIN        8

// RGB status LED (D2, Würth 150120M173000, common anode on +5V, 220R each)
// Active LOW: a pin driven LOW turns its color on.
// Only pin 22 (red) has hardware PWM on Teensy 4.0; 20 and 21 are on/off.
#define RGB_RED_PIN     22      // header P2-5
#define RGB_GREEN_PIN   21      // header P2-6
#define RGB_BLUE_PIN    20      // header P2-7

// Timing (non-blocking loop)
#define TEMP_READ_INTERVAL_MS   1000   // how often to request temperature
#define TEC_SERIAL_TIMEOUT_MS   200    // max wait for TEC response (MTD415T replies can take >50 ms)
#define TEC_COMMAND_GAP_MS      30     // pause between TEC commands (MTD415T drops back-to-back ones)

// Serial buffers (no dynamic String allocation)
#define CMD_BUF_SIZE  64
#define TEC_BUF_SIZE  32

// ============================================================================
// Hardware objects
// ============================================================================

Adafruit_MCP9808 tempsensor = Adafruit_MCP9808();
IntervalTimer gateTimer;

// ============================================================================
// Timer / frequency counting
// ============================================================================

typedef struct {
  IMXRT_TMR_t *timer;
  int timerchannel;
  int pin;
  int pinconfig;
  volatile uint32_t *inputselectreg;
  int inputselectval;
} timerinfo_t;

const timerinfo_t timerlist[] = {
  {&IMXRT_TMR4, 1, 6, 1, NULL, 0},   // ch 0: QCM1, sensor    (PCB "REF IN")
  {&IMXRT_TMR4, 2, 9, 1, NULL, 0}    // ch 1: QCM2, reference (PCB "SENS IN")
};

#define NUM_TIMERS (sizeof(timerlist) / sizeof(timerinfo_t))

volatile bool     count_update = false;
volatile uint32_t count_output[NUM_TIMERS];

// ============================================================================
// ISR: gate timer — runs every GATE_INTERVAL µs
// ============================================================================

static uint16_t read_count(unsigned int n) {
  static uint16_t prior[NUM_TIMERS];
  if (n >= NUM_TIMERS) return 0;
  uint16_t count = (timerlist[n].timer)->CH[timerlist[n].timerchannel].CNTR;
  uint16_t inc = count - prior[n];   // handles 16-bit wrap automatically
  prior[n] = count;
  return inc;
}

void gate_timer() {
  static unsigned int count = 0;
  static uint32_t accum[NUM_TIMERS];

  for (unsigned int i = 0; i < NUM_TIMERS; i++) {
    accum[i] += read_count(i);
  }

  if (++count >= GATE_ACCUM) {
    for (unsigned int i = 0; i < NUM_TIMERS; i++) {
      count_output[i] = accum[i];
      accum[i] = 0;
    }
    count_update = true;
    count = 0;
  }
}

// ============================================================================
// Non-blocking TEC serial communication
// ============================================================================

enum TecState {
  TEC_IDLE,
  TEC_WAIT_RESPONSE
};

static TecState   tec_state = TEC_IDLE;
static uint32_t   tec_idle_since = 0;   // when the last request finished
static uint32_t   tec_request_time = 0;
static char       tec_buf[TEC_BUF_SIZE];
static uint8_t    tec_buf_pos = 0;

// Read a line from Serial1 into tec_buf without blocking.
// Returns true when a complete line is available.
static bool tec_read_line() {
  while (Serial1.available()) {
    char c = Serial1.read();
    if (c == '\n' || c == '\r') {
      if (tec_buf_pos > 0) {
        tec_buf[tec_buf_pos] = '\0';
        tec_buf_pos = 0;
        return true;
      }
      // skip empty lines
    } else if (tec_buf_pos < TEC_BUF_SIZE - 1) {
      tec_buf[tec_buf_pos++] = c;
    }
  }
  return false;
}

static void tec_flush() {
  while (Serial1.available()) {
    Serial1.read();
  }
}

// ---------------------------------------------------------------------------
// TEC request queue: one request on the wire at a time, every response tagged.
//   tag 'T' -> "T<mK>"        actual temperature   ("Te?")
//   tag 'I' -> "I<mA>"        TEC current          ("A?", <0 heating, >0 cooling)
//   tag 'E' -> "E<bits>"      error register       ("E?")
//   tag 'R' -> "R<cmd>=<resp>" reply to a command forwarded from the PC
// Polls and PC commands share this queue, so a reply can never be
// attributed to the wrong request.
// ---------------------------------------------------------------------------

#define TEC_QUEUE_LEN  8

typedef struct {
  char tag;
  char cmd[CMD_BUF_SIZE];
} tec_req_t;

static tec_req_t tec_queue[TEC_QUEUE_LEN];
static uint8_t   tec_q_head = 0, tec_q_count = 0;
static tec_req_t tec_current;

static bool tec_enqueue(char tag, const char *cmd) {
  if (tec_q_count >= TEC_QUEUE_LEN) return false;
  tec_req_t *r = &tec_queue[(tec_q_head + tec_q_count) % TEC_QUEUE_LEN];
  r->tag = tag;
  strncpy(r->cmd, cmd, CMD_BUF_SIZE - 1);
  r->cmd[CMD_BUF_SIZE - 1] = '\0';
  tec_q_count++;
  return true;
}

// Advance the TEC state machine. Call every loop iteration.
static void tec_service(uint32_t now) {
  switch (tec_state) {
    case TEC_IDLE:
      if (tec_q_count == 0) return;
      // The MTD415T ignores a command that arrives right after its previous
      // reply: leave a short gap between requests.
      if (now - tec_idle_since < TEC_COMMAND_GAP_MS) return;
      tec_current = tec_queue[tec_q_head];
      tec_q_head = (tec_q_head + 1) % TEC_QUEUE_LEN;
      tec_q_count--;
      tec_flush();                      // drop any stale bytes
      tec_buf_pos = 0;
      Serial1.println(tec_current.cmd);
      tec_request_time = now;
      tec_state = TEC_WAIT_RESPONSE;
      return;

    case TEC_WAIT_RESPONSE:
      if (tec_read_line()) {
        if (tec_current.tag == 'R') {
          Serial.printf("R%s=%s\n", tec_current.cmd, tec_buf);
        } else {
          Serial.printf("%c%s\n", tec_current.tag, tec_buf);
        }
        tec_state = TEC_IDLE;
        tec_idle_since = now;
      } else if (now - tec_request_time > TEC_SERIAL_TIMEOUT_MS) {
        // No answer: polls stay silent (GUI shows "not detected"),
        // PC commands get an empty reply so the caller is not left waiting.
        if (tec_current.tag == 'R') {
          Serial.printf("R%s=\n", tec_current.cmd);
        }
        tec_state = TEC_IDLE;
        tec_idle_since = now;
      }
      return;
  }
}

// ============================================================================
// Non-blocking PC command handling
// ============================================================================

static char     cmd_buf[CMD_BUF_SIZE];
static uint8_t  cmd_buf_pos = 0;

// Read a line from Serial (USB) without blocking.
// Returns true when a complete command is available.
static bool pc_read_line() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (cmd_buf_pos > 0) {
        cmd_buf[cmd_buf_pos] = '\0';
        cmd_buf_pos = 0;
        return true;
      }
    } else if (cmd_buf_pos < CMD_BUF_SIZE - 1) {
      cmd_buf[cmd_buf_pos++] = c;
    }
  }
  return false;
}

// ============================================================================
// RGB status LED
// ============================================================================

// r: 0-255 (PWM). g, b: on if >= 128 (no PWM on pins 20/21).
static void rgb_set(uint8_t r, uint8_t g, uint8_t b) {
  analogWrite(RGB_RED_PIN, 255 - r);                     // active LOW
  digitalWrite(RGB_GREEN_PIN, (g >= 128) ? LOW : HIGH);
  digitalWrite(RGB_BLUE_PIN,  (b >= 128) ? LOW : HIGH);
}

static void rgb_begin() {
  pinMode(RGB_RED_PIN, OUTPUT);
  pinMode(RGB_GREEN_PIN, OUTPUT);
  pinMode(RGB_BLUE_PIN, OUTPUT);
  rgb_set(0, 0, 255);   // openQCM blue
}

// ============================================================================
// TEC regulation enable (MTD415T ENABLE pin: LOW = enabled, HIGH = disabled)
// ============================================================================

static bool tec_enabled = false;

static void tec_set_enabled(bool on) {
  tec_enabled = on;
  digitalWrite(ENABLE_PIN, on ? LOW : HIGH);
}

// Local commands (not forwarded to the TEC). Returns true if handled.
//   #RGB r,g,b       set status LED
//   #TEC ON|OFF|?    enable/disable TEC regulation, or query state
static bool handle_local_command(const char *cmd) {
  if (strncmp(cmd, "#TEC", 4) == 0) {
    const char *arg = cmd + 4;
    while (*arg == ' ') arg++;
    if (strcasecmp(arg, "ON") == 0)       tec_set_enabled(true);
    else if (strcasecmp(arg, "OFF") == 0) tec_set_enabled(false);
    else if (strcmp(arg, "?") != 0) {
      Serial.println("#TEC ERR usage: #TEC ON|OFF|?");
      return true;
    }
    Serial.printf("#TEC %s\n", tec_enabled ? "ON" : "OFF");
    return true;
  }
  if (strncmp(cmd, "#RGB", 4) != 0) return false;
  int r, g, b;
  if (sscanf(cmd + 4, " %d,%d,%d", &r, &g, &b) == 3) {
    rgb_set(constrain(r, 0, 255), constrain(g, 0, 255), constrain(b, 0, 255));
    Serial.printf("#RGB %d,%d,%d OK\n", r, g, b);
  } else {
    Serial.println("#RGB ERR usage: #RGB r,g,b");
  }
  return true;
}

// ============================================================================
// Setup
// ============================================================================

void setup() {
  Serial.begin(115200);
  Serial1.begin(115200);

  rgb_begin();

  pinMode(STATUS_TEC, INPUT_PULLDOWN);   // reads 0 when no TEC module is fitted
  pinMode(CTRL_SWITCH_PIN, OUTPUT);
  pinMode(ENABLE_PIN, OUTPUT);

  // MTD415T powered (Q1 on) so the temperature (T) can always be read,
  // but TEC regulation DISABLED at startup (ENABLE is low-active).
  // Use "#TEC ON" / "#TEC OFF" to switch regulation.
  digitalWrite(CTRL_SWITCH_PIN, LOW);
  tec_set_enabled(false);

  pinMode(OUTPUT_PIN, OUTPUT);
  pinMode(PWM_COOL_FAN, OUTPUT);
  pinMode(RPM_COOL_FAN, OUTPUT);

  tempsensor.begin();

  // Wait for MTD415T startup
  delay(MTD415T_TIME_SEC_STARTUP);
  tec_flush();

  // QCM Frequency Measurement: enable QuadTimer clocks
  CCM_CCGR6 |= CCM_CCGR6_QTIMER1(CCM_CCGR_ON) | CCM_CCGR6_QTIMER2(CCM_CCGR_ON)
             | CCM_CCGR6_QTIMER3(CCM_CCGR_ON) | CCM_CCGR6_QTIMER4(CCM_CCGR_ON);

  // Configure timer channels for edge counting
  for (unsigned int i = 0; i < NUM_TIMERS; i++) {
    IMXRT_TMR_t *timer = timerlist[i].timer;
    int ch = timerlist[i].timerchannel;
    timer->CH[ch].CTRL   = 0;
    timer->CH[ch].CNTR   = 0;
    timer->CH[ch].LOAD   = 0;
    timer->CH[ch].COMP1  = 65535;
    timer->CH[ch].CMPLD1 = 65535;
    timer->CH[ch].SCTRL  = 0;
    timer->CH[ch].CTRL   = TMR_CTRL_CM(1) | TMR_CTRL_PCS(ch) | TMR_CTRL_LENGTH;
    int pin = timerlist[i].pin;
    *portConfigRegister(pin) = timerlist[i].pinconfig;
    if (timerlist[i].inputselectreg) {
      *timerlist[i].inputselectreg = timerlist[i].inputselectval;
    }
  }

  // Start the gate timer ISR
  gateTimer.begin(gate_timer, GATE_INTERVAL);
}

// ============================================================================
// Main loop — fully non-blocking
// ============================================================================

void loop() {

  // ----- 1. QCM Frequency: highest priority, checked every iteration -----
  if (count_update) {
    // Atomic read: disable interrupts to prevent ISR from writing
    // between reading channel 0 and channel 1
    noInterrupts();
    uint32_t freq0 = count_output[0];
    uint32_t freq1 = count_output[1];
    count_update = false;
    interrupts();

    int32_t diff = (int32_t)freq1 - (int32_t)freq0;

    // diff = QCM2 - QCM1 (opposite sign to the GUI's dF), used only here:
    // TTL output frequency = |diff|, stop if zero
    if (diff != 0) {
      tone(OUTPUT_PIN, (diff > 0) ? diff : -diff);
    } else {
      noTone(OUTPUT_PIN);
    }

    Serial.printf("F%u,%u,%d\n", freq0, freq1, diff);
  }

  // ----- 2. Periodic temperature / TEC polling -----
  uint32_t now = millis();

  static uint32_t last_poll = 0;
  static uint8_t  poll_count = 0;
  if (now - last_poll >= TEMP_READ_INTERVAL_MS) {
    last_poll = now;

    // Onboard MCP9808 (~5 ms I2C, acceptable) and MTD415T STATUS pin
    float c = tempsensor.readTempC();
    Serial.printf("C%.3f\n", c);
    Serial.printf("S%d\n", digitalRead(STATUS_TEC) ? 1 : 0);

    tec_enqueue('T', "Te?");
    tec_enqueue('I', "A?");
    if (poll_count++ % 5 == 0) {
      tec_enqueue('E', "E?");
    }
  }

  // ----- 3. PC commands: local ones handled here, others queued to the TEC -----
  if (pc_read_line() && !handle_local_command(cmd_buf)) {
    if (!tec_enqueue('R', cmd_buf)) {
      Serial.printf("R%s=BUSY\n", cmd_buf);
    }
  }

  // ----- 4. TEC serial state machine (non-blocking) -----
  tec_service(now);
}
