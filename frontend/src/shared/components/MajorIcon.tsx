import {
  BrainCircuit,
  Briefcase,
  Code2,
  Cpu,
  Database,
  GraduationCap,
  Layers,
  Shield,
} from 'lucide-react';
import { MajorThemeIconKey } from '../api/catalog';

export function MajorIcon({
  iconKey,
  className = 'h-5 w-5',
}: {
  iconKey: MajorThemeIconKey;
  className?: string;
}) {
  switch (iconKey) {
    case 'cyber':
      return <Shield className={className} />;
    case 'ai':
      return <BrainCircuit className={className} />;
    case 'se':
      return <Code2 className={className} />;
    case 'cs':
      return <Cpu className={className} />;
    case 'is':
      return <Database className={className} />;
    case 'it':
      return <Layers className={className} />;
    case 'business':
      return <Briefcase className={className} />;
    default:
      return <GraduationCap className={className} />;
  }
}
