"""Streamlit screens for the simulated housing payments."""
import streamlit as st
import db


def season_groups(rates):
    # Fall and Spring have the same prices, so they get shown together as "Fall / Spring"
    groups=[]
    for season in db.HOUSING_SEASONS:
        rows=[r for r in rates if r['season']==season]
        if not rows:continue
        prices=[(r['room_type'],r['housing_fee'],r['security_deposit'],r['utilities_fee']) for r in rows]
        for group in groups:
            if group[2]==prices:
                group[0].append(season)
                break
        else:groups.append(([season],rows,prices))
    return [(seasons,rows) for seasons,rows,_ in groups]


def render(user_id,staff=False):
    st.markdown('### Housing fees & payments')
    st.caption('Payments here are simulated. No real money is transferred and no card details are collected.')
    # one small table per season group instead of one long table with 12 rows
    for seasons,rows in season_groups(db.housing_rates()):
        st.markdown('**'+' / '.join(seasons)+'**')
        st.dataframe([{'Room type':r['room_type'],'Housing fee (AED)':r['housing_fee'],
            'Deposit (AED)':r['security_deposit'],'Utilities (AED)':r['utilities_fee'],
            'Total (AED)':r['housing_fee']+r['security_deposit']+r['utilities_fee']} for r in rows],hide_index=True,width='stretch')
    if staff:
        st.markdown('#### Create a charge for an approved application')
        approved=[r for r in db.housing_records(user_id,staff=True) if r['status']=='Approved']
        if not approved:st.info('Approve a housing application before creating a charge.')
        else:
            with st.form('create_charge'):
                application=st.selectbox('Approved housing application',approved,
                    format_func=lambda x:f"#{x['id']} · {x['student_name']} · {x['semester']} · {x['room_type']}")
                season=st.selectbox('Season',db.HOUSING_SEASONS)
                room_type=st.selectbox('Room type for charge',db.HOUSING_ROOM_TYPES)
                create=st.form_submit_button('Create charge',type='primary')
            if create:
                try:
                    existing=[r for r in db.staff_charges(user_id) if r['housing_application_id']==application['id']]
                    if existing:raise ValueError('This application already has a housing charge.')
                    db.create_housing_charge(user_id,application['user_id'],season,room_type,application['id'])
                    st.rerun()
                except (ValueError,PermissionError) as error:st.error(str(error))
        st.markdown('#### Housing charges')
        charges=db.staff_charges(user_id)
        if charges:st.dataframe([{k:r[k] for k in ('id','student_name','season','room_type','total_amount','status','created_at')} for r in charges],hide_index=True,width='stretch')
        else:st.info('No housing charges yet.')
        payments=db.staff_payments(user_id)
    else:
        st.markdown('#### My housing charges')
        charges=db.student_charges(user_id)
        if not charges:st.info('No housing charges have been created for your account yet.')
        for charge in charges:
            with st.container(border=True):
                st.write(f"**{charge['season']} · {charge['room_type']}** · {charge['status']}")
                st.metric('Total charge',f"AED {charge['total_amount']:,.2f}")
                st.caption(f"Housing: AED {charge['housing_fee']:,.2f} · Deposit: AED {charge['security_deposit']:,.2f} · Utilities: AED {charge['utilities_fee']:,.2f}")
                if charge['status']!='Paid':
                    method=st.selectbox('Payment method',['Credit/Debit Card','Bank Transfer','Student Account'],key=f"method_{charge['id']}")
                    if st.button('Record payment',key=f"pay_{charge['id']}",type='primary'):
                        try:db.make_payment(user_id,charge['id'],method);st.rerun()
                        except (ValueError,PermissionError) as error:st.error(str(error))
                else:st.success('Payment recorded.')
        payments=db.student_payments(user_id)
    st.markdown('#### Payment records')
    if payments:
        keys=('id','student_name','amount','payment_method','transaction_ref','paid_at') if staff else ('id','amount','payment_method','transaction_ref','paid_at')
        st.dataframe([{k:r[k] for k in keys} for r in payments],hide_index=True,width='stretch')
    else:st.info('No payments recorded yet.')
