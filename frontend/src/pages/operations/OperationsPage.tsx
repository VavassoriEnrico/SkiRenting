import { RentalCustomerPage } from './RentalCustomerPage';

export function OperationsPage({ mode }: { mode: 'rental' | 'sale' }) {
  return <RentalCustomerPage sale={mode === 'sale'} />;
}
