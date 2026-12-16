"""Build the openQCM TWIN user manual: HTML + CSS -> PDF (Google Chrome), with page-numbered summary.
Usage: uv run --no-project --with pymupdf python build.py"""
import os,re,subprocess,time,pymupdf,tempfile,signal
H=os.path.dirname(os.path.abspath(__file__)); OUT=os.path.join(os.path.dirname(H),"openQCM_TWIN_User_Manual_v2.0.pdf")
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DATE="Wednesday, 16 December 2026"; VERSION="2.0"
toc=[]
def h(level,text,sub="",eyebrow="",brk=None):
    i=f"s{len(toc)}"; toc.append((level,re.sub("<[^>]+>","",text),i))
    brk=(level==1) if brk is None else brk
    return (f'<section class="{"brk" if brk else ""}">' if level==1 else "<section>")+(f'<div class=eye>{eyebrow}</div>' if eyebrow else "")+f'<h{level} id={i}>{text}</h{level}>'+(f'<p class=sub>{sub}</p>' if sub else "")+"</section>"
def spec(title,rows): return f'<table class=spec><tr><th colspan=2>{title}</th></tr>'+"".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a,b in rows)+"</table>"
def tab(head,rows,cls=""): return f'<table class="grid {cls}"><tr>'+"".join(f"<th>{x}</th>" for x in head)+"</tr>"+"".join("<tr>"+"".join(f"<td>{c}</td>" for c in r)+"</tr>" for r in rows)+"</table>"
def ul(*x): return "<ul>"+"".join(f"<li>{i}</li>" for i in x)+"</ul>"
def steps(*x): return "<table class=steps>"+"".join(f"<tr><td><b>{n}</b></td><td>{i}</td></tr>" for n,i in enumerate(x,1))+"</table>"
def warn(t): return f'<div class=warn><img src=img/warn.png><div>{t}</div></div>'
def note(t): return f'<p class=note><b>NOTE:</b> {t}</p>'
fign=0
def fig(src,cap,w="100%"):
    global fign; fign+=1
    body=src if src.lstrip().startswith("<") else f'<img src="img/{src}">'
    return f'<figure><div style="width:{w};margin:0 auto">{body}</div><figcaption><b>Fig. {fign}:</b> {cap}</figcaption></figure>'
SIM=" <b>Simulated data</b>, shown only to illustrate the interface; not a measurement of instrument performance."
def p(*x): return "".join(f"<p>{i}</p>" for i in x)

def pinout():
    top=[(290,"TEMP T+",0),(330,"TEMP T−",0),(380,"TEC−",0),(424,"TEC+",0),(500,"SENS IN",2),(593,"SENS OUT",2),(687,"REF IN",1),(781,"REF OUT",1),(862,"FAN GND",0),(900,"FAN VDC",0),(946,"FAN RPM",0),(984,"FAN PWM",0)]
    col={0:"#1583b3",1:"#d9822b",2:"#1583b3"}; s='<svg viewBox="200 -60 880 1090" xmlns="http://www.w3.org/2000/svg"><image href="img/top.png" x="0" y="0" width="1280" height="1066"/>'
    for x,t,k in top:
        y=200 if k else 300
        s+=f'<line x1="{x}" y1="95" x2="{x}" y2="{y}" stroke="{col[k]}" stroke-width="2.5"/><text transform="translate({x+7},88) rotate(-90)" font-size="21" fill="#333">{t}</text>'
    for a,b,t,k in((485,608,"QCM2 reference",2),(672,796,"QCM1 sensor",1)):
        s+=f'<path d="M{a},-38 H{b}" stroke="{col[k]}" stroke-width="5"/><text x="{(a+b)/2}" y="-46" font-size="19" font-weight="600" text-anchor="middle" fill="{col[k]}">{t}</text>'
    for x,y,t in((641,868,"TTL frequency difference"),(887,908,"USB")):
        s+=f'<line x1="{x}" y1="{y}" x2="{x}" y2="965" stroke="#1583b3" stroke-width="2.5"/><text x="{x}" y="990" font-size="21" text-anchor="middle" fill="#333">{t}</text>'
    return s+"</svg>"

def case_conn():
    o,b="#d9822b","#1583b3"; s='<svg viewBox="520 330 1440 1170" xmlns="http://www.w3.org/2000/svg"><image href="img/case_conn.png" x="0" y="0" width="2400" height="1700"/>'
    for x,y,t,c in((1081,1190,"REF OUT",o),(1217,1173,"REF IN",o),(1351,1156,"SENS OUT",b),(1485,1140,"SENS IN",b)):
        s+=f'<line x1="{x}" y1="{y}" x2="{x}" y2="1385" stroke="{c}" stroke-width="4"/><text x="{x}" y="1418" font-size="25" text-anchor="middle" fill="#333">{t}</text>'
    for p,q,t,c in((1025,1272,"QCM 1 — SENSOR",o),(1296,1540,"QCM 2 — REFERENCE",b)):
        s+=f'<path d="M{p},1440 H{q}" stroke="{c}" stroke-width="7"/><text x="{(p+q)/2}" y="1478" font-size="25" font-weight="600" text-anchor="middle" fill="{c}">{t}</text>'
    for x,y,x2,a,t in((840,1120,760,"middle",("FAN","V+  V−")),(1665,1030,1740,"middle",("TEC+  TEC−","T+  T−"))):
        s+=f'<path d="M{x},{y} L{x2},1385" stroke="#666" stroke-width="4"/>'+"".join(f'<text x="{x2}" y="{1418+i*33}" font-size="25" text-anchor="{a}" fill="#333" xml:space="preserve">{z}</text>' for i,z in enumerate(t))
    return s+"</svg>"
def case_rear():
    s='<svg viewBox="400 420 1860 1110" xmlns="http://www.w3.org/2000/svg"><image href="img/case_rear.png" x="0" y="0" width="2400" height="1700"/>'
    for x,y,t in((1467,819,"USB"),(1451,995,"5 VDC PWR TEC")):
        s+=f'<line x1="{x}" y1="{y}" x2="1900" y2="{y}" stroke="#1583b3" stroke-width="5"/><text x="1915" y="{y+11}" font-size="34" fill="#333">{t}</text>'
    return s+'<line x1="1147" y1="1000" x2="1147" y2="1455" stroke="#1583b3" stroke-width="5"/><text x="1147" y="1500" font-size="34" text-anchor="middle" fill="#333">TTL frequency difference</text></svg>'

def content():
    global fign; fign=0; toc.clear(); c=[]; a=c.append
    # ------------------------------------------------------------ notes / safety
    a(h(1,"Preliminary notes"))
    a(h(2,"Temperature")+p("The openQCM TWIN case is 3D-printed in PA12 nylon. This material is resistant up to about 80 °C. However, higher temperatures can significantly change its mechanical properties. It is therefore recommended to operate within the values ranging from 0 °C to 50 °C and not beyond.","The passive and integrated components (IC) of the electronic board have been selected to operate at temperatures in the so-called commercial range, therefore operation is recommended within the temperature limits from 0 °C to 70 °C."))
    a(warn("Using the device at temperatures other than those indicated may significantly alter the materials and components, consequently causing the device to malfunction. The openQCM device is intended solely for use for scientific purposes, R&amp;D applications or demonstration and testing purposes. Users handling the device must comply with the rules of good engineering practice."))
    a(h(2,"Voltage")+p("The main electronics of the openQCM TWIN are designed to be powered with 5 VDC through the connection to the USB port. The thermal control section is designed to be powered separately with continuous 5 VDC and a maximum current of 1.6 A."))
    a(warn("<b>Using a power supply other than that indicated will damage the device.</b> The openQCM device is intended solely for use for scientific purposes, R&amp;D applications or demonstration and testing purposes. Users handling the device must comply with the rules of good engineering practice."))
    a(h(2,"Warnings regarding materials")+p("The openQCM TWIN case is made of <b>PA12 nylon</b> (polyamide 12), 3D-printed by selective laser sintering (SLS). It is heat resistant up to about 80 °C / 176 °F.","When an openQCM fluidic module is used, the only materials in contact with the sample are those of the measuring chamber, consisting of the fluidic cell and the o-ring. The standard exposed material of the fluid cell is the synthetic fluoropolymer PTFE (Teflon®). The standard o-ring is made of FKM Viton®."))
    a(warn("In any case, it is advisable to pay close attention to aggressive chemical materials. Users handling the device must comply with the rules of good engineering practice."))
    a(h(1,"Safety")+p("In no event Novaetech S.r.l. ever be held responsible or liable for any direct, indirect, incidental, special or consequential damages or costs whatsoever resulting from or related to the use or misuse of the openQCM instrument or components thereof, even if Novaetech S.r.l. has been advised, knows of, or should be aware of the possibility of such damages. Novaetech S.r.l. emphasizes the importance of consulting experienced and qualified professionals to assure the best results when using openQCM devices."))
    a(h(2,"Safety Precautions")+p("The safety requirements listed in this manual must be followed in order to avoid personal injury and damage to the openQCM instruments."))
    a(h(2,"General Precautions")+p("RISK OF ELECTRICAL SHOCK. Do not connect openQCM device to electrical power if the enclosure is damaged or any of the covers or panels are removed. Make sure the voltage rating on the instrumentation matches the line voltage available in the lab. Connect only to outlets with safety earth ground. Make sure that the power cord is easily accessible when the equipment has been installed."))
    a(h(2,"Warnings")+p("<b>RISK OF ELECTRICAL SHOCK OR FIRE HAZARD.</b> Switches may produce electrical sparks. Do not use the openQCM devices in the presence of flammable gases, fumes or liquids. The instrument has been designed for indoor use only. Do not expose it to rain, snow or dust. During storage or transport the instrument should be kept dry. Temperatures below 0 °C and above 50 °C should be avoided.",
      "<b>CAUTION!</b> Use only as specified in the operating instructions. Follow all instructions. Skipping steps can result in damage to the openQCM device. Handle carefully when removing the instrument from the transport packaging. The product must always be shipped in either the original packaging supplied by Novaetech S.r.l. or equivalent.",
      "<b>CAUTION!</b> Do not use force when connecting or disconnecting connectors as damage may occur. Do not subject the equipment to external shocks. Do not block or restrict ventilation slots. Do not expose any parts other than the sample volume in the flow module(s) to water or other liquids.",
      "<b>CAUTION!</b> If liquid is spilled on the instrument, disconnect it from the power source and have it checked by an authorized person. When handling chemicals, refer to the safety information from the supplier and general safety regulations in your country. Carry out appropriate decontamination if equipment is exposed to hazardous material. Do not install substitute parts or perform any unauthorized modification to the product. Return the product to Novaetech S.r.l. or other qualified and authorized personnel for service and repair to ensure that safety features are maintained. Before returning the instrument it must be free of hazardous contamination."))
    # ------------------------------------------------------------ intro
    a(h(1,"Introduction to openQCM TWIN","A dual-crystal system for your QCM measurements","GENERAL DESCRIPTION"))
    a(p("The openQCM TWIN is a dual-crystal quartz microbalance system that implements a differential measurement approach through a reference-sensor crystal configuration, specifically designed for gas and vacuum applications. The system employs two oscillator circuits, each driving a separate quartz crystal: one serves as the sensing element exposed to the measurement environment, the other is a reference crystal operating under the same thermal conditions.",
      "Engineered as an OEM solution, the openQCM TWIN is designed to be integrated with custom sensor holders, allowing users to develop application-specific measurement configurations. This makes it suitable for specialized research applications, industrial monitoring systems, or custom vacuum instrumentation.",
      "Both crystal frequencies are measured independently and at the same time. Users can monitor each crystal individually or their frequency difference, and a dedicated TTL output carries the frequency difference for external instruments.",
      "The dual-crystal architecture enables real-time compensation of environmental factors, particularly temperature-induced frequency shifts, which are crucial in gas and vacuum environments. A thermoelectric (TEC) temperature control section, managed by a dedicated controller, further enhances the stability of the system."))
    a(fig("case_hero.png","openQCM TWIN in its case (3D rendering)","66%"))
    a('<div class=brk></div>'+h(2,"How the differential measurement works")+p("For a thin, rigid film deposited uniformly on a quartz crystal, the frequency decreases in proportion to the added mass per unit area (Sauerbrey relation):")+'<p class=eq>Δf = − C<sub>f</sub> · Δm / A</p>'
      +tab(["Crystal","C<sub>f</sub>","Mass per hertz"],[["5 MHz","56.6 Hz cm² µg⁻¹","17.7 ng cm⁻² Hz⁻¹"],["10 MHz","226 Hz cm² µg⁻¹","4.4 ng cm⁻² Hz⁻¹"]])
      +p("Temperature also changes the frequency of a crystal. The sensor sees both mass and temperature, the reference only temperature. The software therefore uses the difference")+'<p class=eq>ΔF = f<sub>1</sub> − f<sub>2</sub> &nbsp;&nbsp; (QCM1 sensor − QCM2 reference)</p>'
      +p("in which the common temperature effect cancels and the mass signal of the sensor remains. The cancellation is complete only if the two crystals have matched temperature curves and share the same thermal path; a fast temperature change can leave a transient in ΔF.")
      +note("the Sauerbrey relation holds for rigid films and small frequency shifts, which is the usual case in gas and vacuum. Viscoelastic films and liquid loading require other models."))
    # ------------------------------------------------------------ specs
    a(h(1,"openQCM TWIN Technical Specifications","Main specifications","TECH-SPECS"))
    a(spec("QCM Sensors",[("Number of sensors","2 (sensor and reference)"),("Frequency range","1 MHz to 25 MHz, fundamental mode")])
     +spec("Measurement Specification",[("Physical quantities","Frequency of each crystal and frequency difference"),("Oscillators","2 × Pierce oscillator, SN74LVC1GX04"),("Measurement window","1 s (500 × 2 ms), one sample per second"),("Frequency resolution","1 Hz per sample; the software applies a 10-sample moving average"),("TTL output","Square wave at |f<sub>2</sub> − f<sub>1</sub>|, updated every second")])
     +spec("Peltier Thermal Control*",[("TEC controller","MTD415T (Thorlabs), digital PID"),("Temperature sensor","10 kΩ NTC thermistor"),("Setpoint range","+5 °C to +45 °C"),("Temperature measurement resolution","&lt; 10 mK (typically 2 mK)"),("TEC compliance voltage","4 V"),("TEC output current","−1.5 A to +1.5 A")])
     +spec("Board temperature",[("Sensor","MCP9808, ±0.25 °C typical accuracy")])
     +spec("Control Unit",[("Microcontroller","Teensy 4.0 based on ARM Cortex-M7"),("Firmware","2.1, C++ Arduino-language based code")])
     +spec("Power",[("Main electronics","USB 5 VDC (via Teensy 4.0)"),("TEC controller supply voltage","4.5 V to 5.5 V"),("TEC controller supply current","1.6 A")])
     +spec("Hardware Dimensions and Weight",[("Case (L × W × H)","78 × 65 × 23 mm, PA12 nylon (SLS)"),("Mainboard (L × W × H)","59.8 × 53.5 × 19.6 mm, ~25 g"),("Mainboard mounting","4 holes, Ø 2.2 mm (M2), 56.4 × 49.5 mm pattern"),("PCB material","Shengyi S1000-H (Tg 150)")])
     +spec("Software",[("Overview","Real-time monitoring of both crystals and of their difference, temperature control, CSV data storage"),("Operating system","Windows 10/11 64-bit (stand-alone program); Windows, macOS and Linux from Python source"),("License","MIT, open source")])
     +'<p class=foot>* All electrical characteristics can be found in the original MTD415T manual.</p>')
    a(h(1,"Package content","What comes with the openQCM TWIN"))
    im=lambda f:f'<img class=acc src="img/{f}">'
    a(tab(["","Description","Quantity"],[[im("case_hero.png"),"openQCM TWIN in its case, with Teensy 4.0 and pre-installed firmware","1"],[im("usb.png"),"USB data cable","1"],[im("tecusb.jpg"),"USB TEC power cable","1"],[im("adaptor.png"),"USB XP Power adaptor 5 V DC, 2.1 A","1"],[im("cable.png"),"Male SMA to male MMCX cable, 200 mm, 50 Ω","5"]],"acc"))
    # ------------------------------------------------------------ electronics
    a(h(1,"Electronic Overview","A modular architecture integrating dual frequency detection, thermal management and digital control","ELECTRONICS"))
    a(p("The openQCM TWIN electronic system comprises several integrated subsystems, each optimized for a specific function. The signal path is summarised in the figure below, the main schematic is reported in the following one."))
    a(fig("measurement_scheme.svg","Measurement scheme of openQCM TWIN"))
    a(fig("board1.png","openQCM TWIN mainboard with Teensy 4.0, inside the case","44%"))
    a(fig("schematic.png","Schematic of openQCM TWIN","80%"))
    a(h(2,"Dual oscillator circuit")+p("The frequency measurement system employs two identical Pierce oscillators based on the SN74LVC1GX04 IC from Texas Instruments (IC1, IC2), a component specifically engineered for crystal oscillator applications. One oscillator drives the sensing crystal exposed to the measurement environment, the other drives the reference crystal. This symmetrical approach helps achieve measurement stability and accuracy.","Each oscillator includes matched components:")
      +ul("A 2.2 MΩ feedback resistor (R8, R10) that ensures proper operation while minimizing power consumption","A 1 kΩ current-limiting resistor (R9, R11) for protection and optimal drive level","100 pF load capacitors (C8, C9 and C11, C12) that provide the necessary phase shift for sustained oscillation","MMCX connectors (73415-0961) for the signal routing")
      +p("Each crystal is connected <b>between the IN and the OUT connector</b> of its oscillator, so each crystal uses two connectors."))
    a(h(2,"TEC control section")+'<img class=side src="img/mtd.jpg">'+p("The thermal management system is built around the MTD415T temperature controller from Thorlabs (U1), a compact module (21.0 × 12.4 mm) for high-precision thermoelectric control. It can deliver TEC currents up to ±1.5 A at 4.0 V compliance voltage, and drives Peltier elements in both heating and cooling modes.","The system uses a 10 kΩ NTC thermistor as the temperature sensor. This configuration provides a measurement resolution better than 10 mK (typically 2 mK) across the control range of +5 °C to +45 °C.","Key features of the TEC control implementation include:")
      +ul("Digital PID control loop with automatic parameter calculation (Ziegler-Nichols method)","UART interface for complete system configuration and monitoring","Multiple safety features: thermal shutdown, current limiting, open-circuit and reverse-polarity detection","Status output for temperature window monitoring")
      +p("<b>Regulation is always off when the TWIN is switched on.</b> The controller is powered, so the temperature can be read, but no current flows in the Peltier element until regulation is enabled from the software."))
    a(h(2,"Power management")+p("The main electronics are powered through the USB connection of the Teensy 4.0, which also carries the data to the PC. Two MIC5219 low-dropout regulators (IC3, IC4) provide separate, low-noise 5 V supplies to the two oscillators.","The TEC section has its own 5 VDC input. The input is protected by a resettable fuse (F1, 2 A), which interrupts the current in case of overload and resets once the fault is cleared. Always use the 5 V adaptor supplied, or an equivalent one."))
    a(h(2,"Digital interface")+p("The Teensy 4.0 manages data acquisition and system control. The two crystal signals are counted by two hardware timers (QuadTimer4) on pins 6 and 9. The MTD415T is controlled through a dedicated UART interface (115,200 baud, 8N1), with additional lines for ENABLE and STATUS.","A TTL signal whose frequency is the absolute difference between the two crystals is generated on a dedicated connector. It can be interfaced with external equipment such as frequency counters and data acquisition systems (DAQ).","To summarize, the main interfaces available are:")
      +ul("USB connection to the PC","TTL output for the frequency difference","I²C board temperature sensor (MCP9808), on the bottom layer of the PCB","RGB status LED, openQCM blue at start-up, programmable from the PC","Fan terminals (PWM and RPM)")
      +note("firmware 2.1 does not control the fan. The PWM and RPM terminals are available for custom firmware."))
    a(h(2,"RF signal management")+p("The two crystal signals are processed through completely separate channels to minimize cross-talk and interference. The PCB layout incorporates an extensive ground plane which, combined with component placement and routing, minimizes electromagnetic interference between channels and from digital circuits. Gold-plated MMCX connectors are used at all RF interfaces."))
    # ------------------------------------------------------------ pinout
    a(h(1,"Connections","Connectors on the case and on the board","HARDWARE"))
    a(h(2,"Connectors on the case"))
    a(fig(case_conn(),"Crystal connectors and terminals. REF and SENS are the names printed on the board inside the case","86%"))
    a(tab(["Label on the case","Function","Name on the board"],[["<b>QCM 1</b>","Sensor crystal (two connectors)","REF OUT, REF IN"],["<b>QCM 2</b>","Reference crystal (two connectors)","SENS OUT, SENS IN"],["TEC+ / TEC−","Peltier element: positive wire to TEC+, negative wire to TEC−","TEC+ / TEC−"],["T+ / T−","10 kΩ NTC thermistor (no polarity)","TEMP"],["V+ / V−","Cooling fan supply","FAN VDC / GND"],["FAN","Fan control and speed monitoring","FAN PWM / RPM"],["Rear side","USB, 5 VDC power input for the TEC, TTL output (see <i>How to connect the device to the power supply and computer</i>)","USB, 5 VDC PWR TEC, OUT TTL"]]))
    a('<div class=brk></div>'+h(2,"Connectors on the board"))
    a(fig(pinout(),"Connectors of the openQCM TWIN board. Orange: QCM1 (sensor). Blue: QCM2 (reference)","54%"))
    a(warn("<b>Always follow the QCM 1 / QCM 2 labels on the case.</b> The names printed on the board inside are crossed: the sensor crystal (QCM1) uses the connectors printed <b>REF</b>, and the reference crystal (QCM2) those printed <b>SENS</b>."))
    a(tab(["Connector","Function"],[["TEMP T+ / T−","10 kΩ NTC thermistor (two wires)"],["TEC−","To the <b>negative</b> terminal of the Peltier element (usually the black wire)"],["TEC+","To the <b>positive</b> terminal of the Peltier element (usually the red wire)"],["REF IN / REF OUT","Sensor crystal (QCM1), Teensy pin 6"],["SENS IN / SENS OUT","Reference crystal (QCM2), Teensy pin 9"],["OUT TTL","Frequency difference in TTL format"],["FAN GND / VDC","Cooling fan supply (printed PWR FUN on the board)"],["FAN RPM / PWM","Fan speed monitoring and control (printed FUN on the board)"],["USB","Micro USB: device power supply, PC communication, data acquisition and control"],["5 VDC PWR TEC","Power input for TEC operation, 5 VDC"]]))
    a(h(1,"Design","Comments about the dimensions","HARDWARE"))
    a(p("The openQCM TWIN is supplied with the board already mounted in its PA12 nylon case. The dimensions of the board are given here for users who want to integrate it in their own system.","The openQCM TWIN board has overall dimensions of 59.8 mm × 53.5 mm. Four 2.2 mm diameter holes at the corners, on a 56.4 mm × 49.5 mm pattern, accommodate M2 screws.","The components require a minimum clearance of 16.9 mm from the mounting surface, with a PCB thickness of 1.6 mm. Consider additional clearance for cable connections, particularly for the RF connectors and terminal blocks on the top edge, and for the USB connector.","If you mount the board in your own system, use a stable, flat surface and all four mounting points."))
    a(fig("dims.png","Dimensions of the openQCM TWIN board (mm)"))
    a(note("the TWIN has no vacuum rating. In vacuum applications the crystals sit in the holder inside the chamber, and the TWIN stays outside, connected through a feedthrough."))
    # ------------------------------------------------------------ setup
    a(h(1,"openQCM TWIN setup","Step-by-step tutorial","HOW-TO"))
    a(p("The TWIN is designed for indoor use in a laboratory. Avoid air conditioning flows, direct sunlight and electromagnetic sources such as smartphones and motors."))
    a(h(2,"How to connect the crystals")+steps("Choose which crystal is the sensor and which is the reference. <b>The reference must have the higher frequency.</b>","Connect the <b>sensor</b> crystal to the two connectors marked <b>QCM 1</b> on the case, one for each electrode.","Connect the <b>reference</b> crystal to the two connectors marked <b>QCM 2</b>, one for each electrode.","Place the two crystals so that they share the same temperature. Only the sensor must be exposed to the sample."))
    a(p("The order of the crystals matters because the mass deposited on the sensor lowers its frequency: if the sensor already has the lower frequency, ΔF moves away from zero and never crosses it. If the order is inverted, ΔF would cross zero and the TTL output, which carries only the absolute difference, would be ambiguous. The software warns you if the crystals are inverted."))
    a(note("keep the cables to the crystals short and shielded, and do not move them during the measurement."))
    a(h(2,"How to connect the Peltier element and the thermistor (optional)")+p("The Peltier element and the thermistor are not included: choose them according to your holder, within the limits of the controller: <b>TEC current up to 1.5 A, voltage up to 4 V, 10 kΩ NTC thermistor</b>. If you do not use them, skip this section: the <i>Peltier (TEC)</i> tab of the software may show <i>Not detected</i> or an error, and the frequency measurement is not affected.")+steps("With the power disconnected, connect the thermistor to the <b>T+</b> and <b>T−</b> terminals.","Connect the positive wire of the Peltier element (usually red) to <b>TEC+</b> and the negative wire (usually black) to <b>TEC−</b>.","Ensure a good thermal contact between the thermistor and the crystal holder, and provide a heat sink on the other side of the Peltier element."))
    a(warn("Always observe the correct polarity for the TEC connections. With the wrong polarity the controller heats instead of cooling and the temperature runs away from the setpoint. At the first start, watch the temperature: if it moves away from the setpoint, switch the regulation off at once."))
    a('<div class=brk></div>'+h(2,"How to connect the device to the power supply and computer")+steps("If you use the temperature control, connect the <b>USB TEC power cable</b> to the 5 V power adaptor and to the <b>5 VDC PWR TEC</b> input.","Connect the power adaptor to the power grid.","Connect the <b>USB data cable</b> to the PC. The status LED turns blue."))
    a(fig(case_rear(),"Rear side: USB, 5 VDC power input for the TEC and TTL output","80%"))
    a(p("No driver is needed: the TWIN appears as a standard USB serial device on Windows 10/11, macOS and Linux."))
    # ------------------------------------------------------------ software
    a(h(1,"Setup the software","openQCM TWIN software version 2.1","SOFTWARE"))
    a(warn("Software 2.1 requires <b>firmware 2.1</b> on the Teensy 4.0. If your TWIN has an older firmware, update it first (see <i>Firmware</i>)."))
    a(h(2,"Windows")+steps('Download the program:<br><a href="https://openqcm.com/downloads/twin/openQCM_TWIN_2.1.0_win64.exe">https://openqcm.com/downloads/twin/openQCM_TWIN_2.1.0_win64.exe</a>',"Copy it to any folder and double-click it. No installation is needed.","If Windows SmartScreen shows a warning, choose <i>More info → Run anyway</i>. This happens because the program is not code-signed.","Wait a few seconds: the first start is slower because the program unpacks itself."))
    a(p("Requirements: Windows 10/11 64-bit, display of at least 1280 × 720."))
    a(h(2,"macOS, Linux and Windows from source")+p("Python 3.8 or later is required. Open a terminal and type:")+'<pre>git clone https://github.com/openQCM/openQCM_Dual_Quartz_Sensors.git\ncd openQCM_Dual_Quartz_Sensors\ngit checkout openqcm-twin-2.1\npip install -r requirements.txt\npython run.py</pre>')
    a(h(1,"Your first measurement","Step-by-step tutorial","SOFTWARE"))
    a(steps("Connect the TWIN to the PC and start the software. The TWIN appears in the <b>DEVICE</b> list as <i>TWIN · SN</i> followed by its serial number.","Click <b>Connect</b>. One sample per second arrives: ΔF, QCM1 and QCM2 are plotted and the live readings are updated.","If you use the Peltier element, open <b>Temperature → Peltier (TEC)</b>, enter the setpoint, click <b>Apply</b>, then switch the regulation on. Wait for the status <i>Stable</i>.","Wait for a stable baseline, then click <b>Tare ΔF</b> to set the current ΔF as zero.","Click <b>● Record to CSV</b> and choose the file.","Run your experiment.","Click <b>■ Stop recording</b> to close the file, then <b>Disconnect</b>."))
    a(fig("start.png","openQCM TWIN software at start-up, with the TWIN detected. The serial number is an example","88%"))
    a(h(1,"Software Graphic User Interface","General description","SOFTWARE"))
    a(fig("qcm.png","QCM Monitoring tab during a recording."+SIM))
    a(tab(["Area","Content"],[["<b>Header</b>","Recording indicator with the elapsed time (only while recording) and connection indicator"],["<b>DEVICE</b>","List of the serial ports, ↻ to scan again, Connect / Disconnect. While disconnected, the list is updated every 2 s"],["<b>LIVE READINGS</b>","10-sample moving averages of ΔF, QCM1 and QCM2; Tare ΔF and Reset"],["<b>RECORDING</b>","Record to CSV / Stop recording, file name, duration and number of samples"],["<b>VIEW</b>","Autoscale, Raw (shows the single samples as grey dots), Clear"],["<b>Status bar</b>","Last message, number of samples, sample rate, elapsed time and software version"]]))
    a(h(2,"ΔF plot")+p("The upper plot shows ΔF = QCM1 − QCM2, in Hz. <b>Tare ΔF</b> (Ctrl+T) stores the current averaged ΔF as zero and marks the instant with a dashed vertical line. <b>Reset</b> removes the tare and returns to the absolute value. The CSV file always contains both the absolute and the tared ΔF."))
    a(h(2,"QCM1 / QCM2 plot")+p("The lower plot shows the two frequencies on separate axes: QCM1 in orange on the left axis, QCM2 in blue on the right axis. Each channel is scaled to its own data, so small variations remain visible. The channel with the higher frequency is always in the upper part of the plot."))
    a(h(2,"Zoom and pan")+tab(["Action","Effect"],[["Wheel inside a plot","Zoom around the cursor"],["Left drag inside a plot","Pan or zoom-to-box, depending on the mode chosen in the right-click menu"],["Wheel or drag on the left / right axis","Acts on QCM1 only / QCM2 only"],["Right-click → <i>Reset zoom</i>","Fit to the data once"],["Right-click → <i>Auto-scale</i>, or <b>Autoscale</b>","Continuous automatic scaling"]])
      +p("All plots share the time axis: zooming in time on one plot applies to the others."))
    a(h(2,"Clear")+p("<b>Clear</b> erases all plots and restarts the elapsed time. A running recording continues: its relative time restarts from 0, while date and time are kept. The tare value is kept."))
    a(h(2,"Crystal-order warning")+p("If the reference (QCM2) has a lower frequency than the sensor (QCM1), the software shows the message below. Acquisition and recording continue. Swap the two crystals between QCM1 and QCM2, then press <b>Clear</b>."))
    a(fig("swap.png","Crystal-order warning. Example values","48%"))
    # ------------------------------------------------------------ thermal
    a(h(1,"Thermal Control","Temperature tab","SOFTWARE"))
    a(h(2,"Peltier (TEC)"))
    a(fig("temp_peltier.png","Peltier (TEC) tab with the regulation on."+SIM,"92%"))
    a(steps("Enter the <b>Setpoint</b> (5.000 to 45.000 °C) and click <b>Apply</b>. The setpoint accepted by the controller is read back and shown.","Click <b>Regulation OFF</b> to switch the regulation on. The button changes only when the device confirms.","Wait for the status <i>Stable</i>."))
    a(tab(["Status","Meaning"],[["<i>Not detected</i>","The controller does not answer: not powered or not fitted"],["<i>Measuring only</i>","Regulation off: the temperature is read, no current flows in the Peltier element"],["<i>Settling</i>","Regulation on, temperature outside the control window"],["<i>Stable</i>","Regulation on, temperature inside the control window"],["<i>Error</i>","The controller reports a fault, described below the controls"]]))
    a(p("The Peltier current is negative when heating and positive when cooling. The errors reported by the controller are: internal over-temperature, thermal latch-up, cycling time too small, no sensor detected, no TEC detected, TEC polarity reversed, value out of range, invalid command."))
    a(h(2,"Suggestions for a thermal check")+p("Before working near the limits of the range, check that the temperature of the laboratory is not too high and that the heat sink is not already hot. Do not reach low temperatures too quickly: the heat removed may warm up the heat sink faster than it can be dissipated. If you keep a low temperature for a long time, provide ventilation directed towards the heat sink."))
    a(h(2,"Board")+p("This tab shows the temperature of the electronics next to the Teensy, with minimum and maximum. It is useful to check self-heating and ventilation. It is <b>not</b> the temperature of the crystals or of the sample."))
    a(fig("temp_board.png","Board temperature tab."+SIM,"76%"))
    # ------------------------------------------------------------ data
    a(h(1,"Recording data","CSV file format","SOFTWARE"))
    a(p("Click <b>● Record to CSV</b> (available only when connected) and choose the file. The proposed name is <i>openQCM_TWIN_YYYYMMDD_HHMMSS.csv</i>. One row per second is written and saved to disk immediately, so the data are safe even if the program is closed abruptly."))
    a(tab(["Column","Unit","Content"],[["<code>Date</code>","","Date of the PC, YYYY-MM-DD"],["<code>Time</code>","","Time of the PC, HH:MM:SS.mmm"],["<code>Relative_Time_s</code>","s","Time since the first sample (restarts after Clear)"],["<code>QCM1_Sensor_Hz</code>","Hz","Sensor frequency"],["<code>QCM2_Reference_Hz</code>","Hz","Reference frequency"],["<code>Delta_Frequency_Hz</code>","Hz","QCM1 − QCM2, absolute"],["<code>Delta_Frequency_Tared_Hz</code>","Hz","QCM1 − QCM2 − tare"],["<code>Tare_Hz</code>","Hz","Tare value in use (0 if none)"]]))
    a(note("the frequency columns contain 10-sample moving averages, not the single 1 s samples. Temperatures are not written to the file."))
    # ------------------------------------------------------------ firmware
    a(h(1,"Firmware","Update and customization guide","FIRMWARE"))
    a(p("The openQCM TWIN is an open platform: users are free to develop their own firmware and software. The source code of firmware 2.1 is available in the openQCM repository (see <i>References</i>)."))
    a(h(2,"How to update the firmware")+p("Your TWIN is supplied with the firmware already installed: an update is needed only when a new version is released. The push-button of the Teensy 4.0 is inside the case: contact Novaetech before opening it.")+steps('Download firmware 2.1:<br><a href="https://openqcm.com/downloads/twin/openQCM_TWIN_fw_2.1_teensy40_150MHz.hex">https://openqcm.com/downloads/twin/openQCM_TWIN_fw_2.1_teensy40_150MHz.hex</a>','Install and open <b>Teensy Loader</b> (<a href="https://www.pjrc.com/teensy/loader.html">https://www.pjrc.com/teensy/loader.html</a>).',"Close the openQCM software and connect the TWIN with the USB data cable.","In Teensy Loader choose <i>File → Open HEX File</i> and select the downloaded file.","Press the push-button on the Teensy 4.0, then click <i>Program</i> and <i>Reboot</i> if they do not start automatically.","The status LED turns blue: the TWIN is ready."))
    a(h(2,"Frequency measurement")+p("Each oscillator drives a 16-bit hardware counter. Every 2 ms the firmware reads the increment of both counters and accumulates it; after 500 readings the two totals are the frequencies in Hz over a window of 1 s. The counters are never stopped or reset, so no edge is lost between two windows, and both are read at the same instant."))
    a('<div class=brk></div>'+h(2,"Serial protocol")+p("The TWIN sends lines of ASCII text over USB. The baud rate setting of the port is ignored."))
    a(tab(["Line from the TWIN","Content","Interval"],[["<code>F&lt;QCM1&gt;,&lt;QCM2&gt;,&lt;QCM2−QCM1&gt;</code>","Frequencies in Hz. The third value drives the TTL output and has the opposite sign of ΔF in the software","1 s"],["<code>C&lt;value&gt;</code>","Board temperature, °C","1 s"],["<code>T&lt;value&gt;</code>","Thermistor temperature, thousandths of °C","1 s"],["<code>I&lt;value&gt;</code>","TEC current, mA (&lt; 0 heating, &gt; 0 cooling)","1 s"],["<code>S&lt;0|1&gt;</code>","1 = temperature inside the control window","1 s"],["<code>E&lt;bits&gt;</code>","Error register of the MTD415T","5 s"],["<code>R&lt;command&gt;=&lt;reply&gt;</code>","Reply of the MTD415T to a command","on request"]]))
    a(tab(["Command to the TWIN","Action"],[["<code>#TEC ON</code><br><code>#TEC OFF</code><br><code>#TEC ?</code>","Enable / disable / query the regulation"],["<code>#RGB r,g,b</code>","Colour of the status LED (0 to 255; green and blue are only on or off)"],["any other line","Forwarded to the MTD415T, for example <code>T25000</code> sets 25.000 °C and <code>T?</code> reads the setpoint"]]))
    # ------------------------------------------------------------ troubleshooting
    a(h(1,"Troubleshooting","Is everything OK?","HOW-TO"))
    a(tab(["Symptom","Cause and remedy"],[["The TWIN is not in the list","Check the USB cable: it must carry data, not only power. Press ↻. On Windows, look for a <i>USB Serial Device (COMx)</i> in Device Manager"],["<i>Waiting for data…</i> does not change","Wrong port, or firmware not running. Disconnect, reconnect the USB cable and connect again. Close any other program using the port"],["<i>No data from the device for more than 5 s</i>","Check the USB cable and reconnect the TWIN"],["A channel reads 0 or an unstable value","The crystal does not oscillate: check both cables of the crystal, the contacts and the crystal"],["<i>Swap the crystals</i> appears","The reference has the lower frequency. Swap the crystals between QCM1 and QCM2"],["Mass on the sensor changes QCM2 instead of QCM1","The crystals are on the wrong connectors: QCM 1 is the sensor, QCM 2 the reference"],["Peltier <i>Not detected</i>","The controller does not answer: check the 5 VDC PWR TEC supply"],["<i>Error: no sensor (thermistor) detected</i>","Thermistor not connected to T+ / T−; the temperature shown is meaningless"],["<i>Error: no TEC detected</i>","Peltier element not connected, or open circuit"],["The temperature does not reach the setpoint","Check that the regulation is on, the 5 V supply, the polarity and the heat sink"]]))
    a(h(1,"References","Documentation and downloads"))
    L=lambda u:f'<a href="{u}">{u}</a>'
    a(tab(["Resource","Link"],[["openQCM TWIN product page",L("https://openqcm.com/about-openqcm-twin")],["Source code of software and firmware",L("https://github.com/openQCM/openQCM_Dual_Quartz_Sensors/tree/openqcm-twin-2.1")],["Teensy 4.0 development board",L("https://www.pjrc.com/store/teensy40.html")],["Temperature controller MTD415T","Data sheet on the Thorlabs website, "+L("https://www.thorlabs.com")],["FreqCountMany by Paul Stoffregen (PJRC)",L("https://github.com/PaulStoffregen/FreqCountMany")],["Sauerbrey relation","G. Sauerbrey, <i>Zeitschrift für Physik</i> 155, 206–222 (1959)"]]))
    a(p("The documentation of the MTD415T is an integral part of the openQCM TWIN system: refer to it for PID tuning, safety thresholds and the complete list of commands."))
    a('<p class=end>openQCM by Novaetech Srl<br>Piazza Bartolo Longo, 28, 80045 Pompei (NA), Italy<br><a href="https://openqcm.com">https://openqcm.com</a></p>')
    return "".join(c)

CSS='''
@font-face{font-family:Inter;src:url(fonts/Inter-300.ttf);font-weight:300;font-style:normal}
@font-face{font-family:Inter;src:url(fonts/Inter-400.ttf);font-weight:400;font-style:normal}
@font-face{font-family:Inter;src:url(fonts/Inter-500.ttf);font-weight:500;font-style:normal}
@font-face{font-family:Inter;src:url(fonts/Inter-600.ttf);font-weight:600;font-style:normal}
@font-face{font-family:Inter;src:url(fonts/Inter-700.ttf);font-weight:700;font-style:normal}
@font-face{font-family:Inter;src:url(fonts/Inter-400Italic.ttf);font-weight:400;font-style:italic}
@font-face{font-family:Inter;src:url(fonts/Inter-600Italic.ttf);font-weight:600;font-style:italic}
@font-face{font-family:Inter;src:url(fonts/Inter-700Italic.ttf);font-weight:700;font-style:italic}
@font-face{font-family:Plex;src:url(fonts/IBMPlexMono-Regular.ttf)}
@page{size:A4;margin:20mm 16mm 20mm 16mm;@bottom-center{content:counter(page);font:8pt Inter;color:#333}}
@page cover{margin:0;@bottom-center{content:""}}
*{box-sizing:border-box}body{margin:0;font:400 9.3pt/1.5 Inter;color:#5f6468}
a{color:#1583b3;text-decoration:none;overflow-wrap:anywhere}b{font-weight:600;color:#44494d}
.cover{page:cover;height:296mm;position:relative;background:#fff;overflow:hidden;break-after:page}
.cover .r{position:absolute;left:4mm;top:62mm;width:200mm}.cover .l{position:absolute;right:16mm;bottom:30mm;width:66mm}.cover div{position:absolute;right:16mm;bottom:21mm;font-size:12pt;color:#222}
.pg{break-after:page;height:250mm;position:relative}.ttl{padding-top:48mm;font-weight:300;font-size:21pt;line-height:1.3;color:#1583b3}.ttl p{color:#222;font-size:17pt;margin-top:9mm}
.col .b{position:absolute;left:80mm;top:38mm;color:#222;width:90mm}.col .a{position:absolute;top:12mm}.col .c{position:absolute;top:105mm}.col .d{position:absolute;top:190mm}.col{color:#333}
.brk{break-before:page}h1{font-weight:300;font-size:23pt;line-height:1.2;color:#1583b3;margin:0 0 2mm;letter-spacing:-.02em}
.eye{font-weight:700;font-style:italic;color:#111;font-size:10pt;margin-bottom:1.5mm}.sub{font-size:12pt;font-weight:300;color:#222;margin:0 0 5mm}
h2{font-weight:300;font-size:14pt;color:#1583b3;margin:5.5mm 0 2mm;padding-left:8mm;break-after:avoid}section{break-inside:avoid;break-after:avoid}
p{margin:0 0 3mm}.eq{text-align:center;font-size:12pt;color:#222}ul{margin:0 0 4mm;padding-left:8mm}li{margin-bottom:1.2mm}li::marker{color:#1583b3}
.warn{display:flex;gap:5mm;align-items:center;color:#e8401c;margin:3mm 0 5mm;break-inside:avoid}.warn b{color:#e8401c}.warn img{width:13mm;flex:none}
.note b{color:#e8962e}figure{margin:4mm 0 6mm;break-inside:avoid;text-align:center}figure img,figure svg{width:100%;display:block}figcaption{font-size:8pt;font-style:italic;color:#1583b3;margin-top:2mm}figcaption b{color:#1583b3}
table{width:100%;border-collapse:collapse;margin:2mm 0 5mm}tr{break-inside:avoid}
.spec{break-inside:avoid;font-size:7.9pt;line-height:1.4;margin:0 0 1.6mm}.spec th{background:#1583b3;color:#fff;font-weight:500;text-align:left;padding:.75mm 2mm}.spec td{border:.3mm solid #cfd5d9;padding:.6mm 2mm;color:#222}.spec td:first-child{width:38%}.spec tr:nth-child(odd) td{background:#f0f3f6}.foot{font-size:7.5pt;text-align:right}
.grid{font-size:8.6pt}.grid th{font-weight:500;text-align:left;color:#1583b3;border-bottom:.5mm solid #444;padding:1.6mm 2mm}.grid td{border:.25mm solid #cfd5d9;padding:1.6mm 2mm;vertical-align:middle}.grid tr:nth-child(odd) td{background:#f2f5f8}
.grid td:first-child{min-width:34mm}table.acc td:nth-child(1){width:42mm;text-align:center;background:#fff!important}table.acc td:nth-child(3),table.acc th:nth-child(3){text-align:center;width:24mm}img.acc{height:22mm;max-width:36mm;object-fit:contain}
.steps{margin-bottom:5mm}.steps td{padding:1.3mm 2mm;border-bottom:.25mm solid #cfd5d9;vertical-align:top}.steps td:first-child{width:11mm}.steps td:first-child b{display:block;width:6.5mm;height:6.5mm;border-radius:50%;background:#1583b3;color:#fff;text-align:center;line-height:6.5mm;font-size:8.5pt}
.side{float:right;width:44mm;margin:0 0 3mm 5mm}pre,code{font-family:Plex;color:#333}pre{background:#f2f5f8;padding:4mm;font-size:8.3pt;break-inside:avoid;white-space:pre-wrap}code{font-size:8.2pt}
.toc a{display:flex;justify-content:space-between;color:#222;padding:.22mm 0;line-height:1.42;font-size:8.8pt}.toc .l2{padding-left:9mm}.end{margin-top:12mm;color:#222}
'''
def html(pages):
    body=content()
    t="".join(f'<a class=l{l} href="#{i}"><span>{x}</span><span>{pages.get(i,"00")}</span></a>' for l,x,i in toc)
    front=f'''<div class=cover><img class=r src=img/case_hero.png><img class=l src=img/logo.png><div>openQCM TWIN</div></div>
<div class="pg ttl">openQCM TWIN:<br>THE DUAL QUARTZ CRYSTAL MICROBALANCE<p>USER MANUAL</p></div>
<div class="pg col"><div class=a>©openQCM by Novaetech Srl<br>December 2026</div><div class=b>openQCM devices are released as scientific open hardware instruments, and they are intended solely for use for SCIENTIFIC, RESEARCH and DEVELOPMENT APPLICATION, DEMONSTRATION, OR EVALUATION PURPOSES and are not considered to be finished end-products fit for general consumer use.</div><div class=c>openQCM by Novaetech Srl<br>Piazza Bartolo Longo, 28<br>80045 Pompei (NA)<br>Italy<br>https://openqcm.com</div><div class=d>Written by: Raffaele Battaglia<br>Date {DATE}<br>Version: {VERSION}<br>For software 2.1 and firmware 2.1</div></div>
<div class=toc><div class=eye style="color:#888;margin-bottom:5mm">SUMMARY</div>{t}</div>'''
    return f'<!doctype html><html lang=en><meta charset=utf-8><title>openQCM TWIN User Manual</title><style>{CSS}</style>{front}{body}'
def render(pages):
    f=os.path.join(H,"manual.html"); open(f,"w").write(html(pages))
    out=os.path.join(tempfile.mkdtemp(),"o.pdf"); prof=tempfile.mkdtemp()
    pr=subprocess.Popen([CHROME,"--headless","--disable-gpu",f"--user-data-dir={prof}","--no-pdf-header-footer","--virtual-time-budget=8000",f"--print-to-pdf={out}","file://"+f],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    last=-1
    for _ in range(90):
        time.sleep(1); n=os.path.getsize(out) if os.path.exists(out) else 0
        if n and n==last: break
        last=n
    pr.send_signal(signal.SIGTERM); return pymupdf.open(out)
def find(d):
    res={}; k=0
    for pno in range(d.page_count):
        for l in d[pno].get_links():
            if l["kind"] in(1,4) and k<len(toc):
                res[toc[k][2]]=l["page"]+1; k+=1
    assert k==len(toc),(k,len(toc)); return res
d=render({}); pg=find(d); d=render(pg); assert find(d)==pg
lv=[[l,t,pg[i]] for l,t,i in toc]; d.set_toc(lv); d.set_metadata({"title":"openQCM TWIN User Manual","author":"openQCM by Novaetech Srl","subject":f"Version {VERSION}, software 2.1, firmware 2.1"})
d.save(OUT,garbage=4,deflate=True); print(OUT,d.page_count,"pages",os.path.getsize(OUT)//1024,"KB")
print("fonts",sorted({x[3].split("+")[-1] for p in d for x in p.get_fonts()}))
