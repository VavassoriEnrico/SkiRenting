import type { SavedSale } from '../sales/sale';

// Solo anteprima: nessuna vendita viene creata nel database.
export const demoSaleReceipt:SavedSale={
  id:'demo-sale',sale_number:1,customer_id:'demo-customer',location_id:'demo-location',
  customer_snapshot:{first_name:'Luca',last_name:'Bianchi',email:'cliente@example.com',phone:'+39 000 0000000'},
  total:'529.60',payment_method:'Carta',notes:'Esempio di vendita con più articoli e quantità.',created_at:'2026-12-12T09:30:00Z',
  items:[
    {id:'demo-ski',inventory_id:'demo-stock-ski',variant_id:'demo-variant-ski',quantity:2,unit_price:'199.90',total:'399.80',material_snapshot:{category_id:'ski',category:'Sci',brand:'Atomic',model:'Redster',year:2026,category_label:'Base',details:{length_cm:170}}},
    {id:'demo-goggles',inventory_id:'demo-stock-goggles',variant_id:'demo-variant-goggles',quantity:1,unit_price:'79.90',total:'79.90',material_snapshot:{category_id:'goggles',category:'Maschere',brand:'Oakley',model:'Target',year:null,category_label:null,details:{lens:'Prizm'}}},
    {id:'demo-helmet',inventory_id:'demo-stock-helmet',variant_id:'demo-variant-helmet',quantity:1,unit_price:'49.90',total:'49.90',material_snapshot:{category_id:'helmet',category:'Caschi',brand:'Head',model:'Radar',year:null,category_label:null,details:{size_label:'M'}}},
  ],
};
