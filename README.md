<!-- The phone sources say "prefers-color-scheme:dark" without a space on purpose. GitHub rewrites the spaced
     form for people who fix their theme, which would drop the width check and show the phone pictures on desktops. -->
<p>
  <picture>
    <source media="(max-width: 600px) and (prefers-color-scheme:dark)" srcset="art/header-phone-dark.svg">
    <source media="(max-width: 600px)" srcset="art/header-phone-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="art/header-dark.svg">
    <img src="art/header-light.svg" width="100%" alt="A black hole drifting left and right over a digital waveform that spells rev4n7. The signals bend around it as it passes.">
  </picture>
  <picture>
    <source media="(max-width: 600px) and (prefers-color-scheme:dark)" srcset="art/stats-phone-dark.svg">
    <source media="(max-width: 600px)" srcset="art/stats-phone-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="art/stats-dark.svg">
    <img src="art/stats-light.svg" width="100%" alt="Stock-style charts of uptime, public repos and commits, and the languages used. Updated daily.">
  </picture><br>
  <sub>The waveform is real output from my Mealy sequence detector in Verilog. It reads “rev4n7” bit by bit and marks every 1011 it finds.</sub>
</p>
