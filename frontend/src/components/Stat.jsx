import React from 'react';
import { AnimatedCounter, Floating3DIcon, Premium3DCard } from './motion';

export default function Stat({ icon: Icon, label, value, hint }) {
  return (
    <Premium3DCard className="stat-card">
      <div className="stat-icon">
        <Floating3DIcon>
          <Icon />
        </Floating3DIcon>
      </div>
      <span>{label}</span>
      <strong><AnimatedCounter value={value} /></strong>
      <small>{hint}</small>
    </Premium3DCard>
  );
}
