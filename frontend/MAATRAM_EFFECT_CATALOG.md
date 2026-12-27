# Maatram Premium Effects Library

This frontend upgrade adds a reusable 120-preset effect catalog plus a global pointer-following ambient spotlight and enhanced focus/hover states. Existing vertical Dock is left intact.

## Effect families
- Pointer & 3D: interactive tilt (existing), pointer spotlight, depth, elevation, reflection, parallax, magnetic hover, perspective, scale, flip.
- Borders & light: golden border, border flow, shine sweep, edge reflection, focus ring, active glow, pulse, soft/medium/strong glow.
- Ambient: gold stars, sparkle, floating particles, gradient flow, ambient light, soft orbs, background depth.
- Entrance: fade, slide, reveal up/down/left/right, zoom, depth reveal, stagger, spring, bounce, elastic, blur reveal.
- Landing: hero reveal, orbit, parallax, shine, CTA lift, login reveal, scroll reveal.
- Sections: section reveal, section sweep, section glow, content stagger, page depth transition, empty-state float.
- Data UI: KPI lift, counter reveal, chart reveal, table row glow/focus/selection, profile glass, data spotlight.
- Forms & system: focus ring, input glow, modal depth, drawer slide, toast entrance, notification pulse, skeleton shimmer.

## 120 preset names
001. mx-reveal-up / mx-effect-001
002. mx-reveal-down / mx-effect-002
003. mx-reveal-left / mx-effect-003
004. mx-reveal-right / mx-effect-004
005. mx-reveal-zoom / mx-effect-005
006. mx-reveal-depth / mx-effect-006
007. mx-stagger / mx-effect-007
008. mx-shine / mx-effect-008
009. mx-gold-border / mx-effect-009
010. mx-border-flow / mx-effect-010
011. mx-spotlight / mx-effect-011
012. mx-glass / mx-effect-012
013. mx-float / mx-effect-013
014. mx-float-soft / mx-effect-014
015. mx-pulse-gold / mx-effect-015
016. mx-star-spark / mx-effect-016
017. mx-skeleton / mx-effect-017
018. mx-chart-reveal / mx-effect-018
019. mx-soft-lift / mx-effect-019
020. mx-deep-lift / mx-effect-020
021. mx-focus-ring / mx-effect-021
022. mx-row-glow / mx-effect-022
023. mx-active-glow / mx-effect-023
024. mx-magnetic / mx-effect-024
025. mx-tilt-lite / mx-effect-025
026. mx-tilt-medium / mx-effect-026
027. mx-tilt-strong / mx-effect-027
028. mx-parallax / mx-effect-028
029. mx-light-sweep / mx-effect-029
030. mx-edge-reflect / mx-effect-030
031. mx-golden-orb / mx-effect-031
032. mx-particle-drift / mx-effect-032
033. mx-sparkle / mx-effect-033
034. mx-glow-soft / mx-effect-034
035. mx-glow-medium / mx-effect-035
036. mx-glow-strong / mx-effect-036
037. mx-shadow-soft / mx-effect-037
038. mx-shadow-deep / mx-effect-038
039. mx-scale-hover / mx-effect-039
040. mx-scale-active / mx-effect-040
041. mx-spring-in / mx-effect-041
042. mx-spring-out / mx-effect-042
043. mx-flip-x / mx-effect-043
044. mx-flip-y / mx-effect-044
045. mx-rotate-hover / mx-effect-045
046. mx-rotate-soft / mx-effect-046
047. mx-perspective / mx-effect-047
048. mx-depth-layer / mx-effect-048
049. mx-blur-in / mx-effect-049
050. mx-blur-out / mx-effect-050
051. mx-fade-in / mx-effect-051
052. mx-fade-up / mx-effect-052
053. mx-fade-down / mx-effect-053
054. mx-fade-left / mx-effect-054
055. mx-fade-right / mx-effect-055
056. mx-fade-scale / mx-effect-056
057. mx-slide-in / mx-effect-057
058. mx-slide-out / mx-effect-058
059. mx-bounce-in / mx-effect-059
060. mx-elastic-in / mx-effect-060
061. mx-pop-in / mx-effect-061
062. mx-pulse / mx-effect-062
063. mx-breathing / mx-effect-063
064. mx-border-glow / mx-effect-064
065. mx-border-shine / mx-effect-065
066. mx-gradient-flow / mx-effect-066
067. mx-gradient-shift / mx-effect-067
068. mx-gold-wash / mx-effect-068
069. mx-glass-edge / mx-effect-069
070. mx-glass-hover / mx-effect-070
071. mx-glass-reveal / mx-effect-071
072. mx-card-focus / mx-effect-072
073. mx-card-selected / mx-effect-073
074. mx-card-hover / mx-effect-074
075. mx-card-press / mx-effect-075
076. mx-button-magnetic / mx-effect-076
077. mx-button-shine / mx-effect-077
078. mx-button-lift / mx-effect-078
079. mx-button-press / mx-effect-079
080. mx-icon-pop / mx-effect-080
081. mx-icon-spin / mx-effect-081
082. mx-icon-glow / mx-effect-082
083. mx-icon-float / mx-effect-083
084. mx-badge-pulse / mx-effect-084
085. mx-badge-shine / mx-effect-085
086. mx-status-reveal / mx-effect-086
087. mx-counter-up / mx-effect-087
088. mx-counter-glow / mx-effect-088
089. mx-chart-bars / mx-effect-089
090. mx-chart-line / mx-effect-090
091. mx-chart-draw / mx-effect-091
092. mx-table-row / mx-effect-092
093. mx-table-focus / mx-effect-093
094. mx-table-select / mx-effect-094
095. mx-form-focus / mx-effect-095
096. mx-form-reveal / mx-effect-096
097. mx-input-glow / mx-effect-097
098. mx-input-lift / mx-effect-098
099. mx-modal-reveal / mx-effect-099
100. mx-modal-depth / mx-effect-100
101. mx-drawer-slide / mx-effect-101
102. mx-toast-in / mx-effect-102
103. mx-notification-pulse / mx-effect-103
104. mx-empty-float / mx-effect-104
105. mx-empty-glow / mx-effect-105
106. mx-hero-orbit / mx-effect-106
107. mx-hero-parallax / mx-effect-107
108. mx-hero-reveal / mx-effect-108
109. mx-hero-shine / mx-effect-109
110. mx-section-reveal / mx-effect-110
111. mx-section-sweep / mx-effect-111
112. mx-section-glow / mx-effect-112
113. mx-content-stagger / mx-effect-113
114. mx-content-depth / mx-effect-114
115. mx-content-fade / mx-effect-115
116. mx-ambient-light / mx-effect-116
117. mx-ambient-stars / mx-effect-117
118. mx-ambient-particles / mx-effect-118
119. mx-pointer-aura / mx-effect-119
120. mx-pointer-shine / mx-effect-120

## Usage
Apply a descriptive class or preset class to a component, e.g. `className="stat-card mx-spotlight mx-gold-border mx-soft-lift"`. The global pointer aura and focus accessibility are automatically active. Avoid stacking multiple continuous animations on one element. Reduced-motion and coarse-pointer devices are respected.
