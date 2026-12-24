import argparse
from pathlib import Path
import random
import datetime
import pandas as pd
import numpy as np
from typing import Dict, Any, List

# Configurations
NUM_CUSTOMERS = 12000
NUM_TRANSACTIONS = 55000

MERCHANT_CATEGORIES = ["SaaS", "E-commerce", "Edtech", "Financial Services", "Gaming"]
PAYMENT_METHODS = ["UPI", "card", "netbanking", "wallet"]

# Failure codes mapping and their characteristics
# Code: (Category, Base Recoverability, Friendly Description)
FAILURE_CODES = {
    "GATEWAY_ERROR_ISSUER_DOWN": ("transient", 0.80, "Bank issuer down or unresponsive"),
    "GATEWAY_ERROR_TIMED_OUT": ("transient", 0.70, "Gateway request timed out"),
    "BAD_REQUEST_PAYMENT_TIMED_OUT": ("transient", 0.60, "Payment session timed out"),
    
    "BAD_REQUEST_PAYMENT_OTP_INCORRECT": ("user_error", 0.45, "Incorrect OTP entered"),
    "BAD_REQUEST_PAYMENT_CANCELLED_BY_USER": ("user_error", 0.35, "Cancelled by user on payment page"),
    
    "BAD_REQUEST_PAYMENT_CARD_DECLINED": ("permanent", 0.12, "Insufficient funds or card status issue"),
    "BAD_REQUEST_PAYMENT_CARD_BLOCKED": ("permanent", 0.05, "Card blocked by issuer bank"),
}

def generate_customers(num_customers=NUM_CUSTOMERS, *, seed=42) -> pd.DataFrame:
    if type(num_customers) is not int or num_customers < 1:
        raise ValueError('num_customers must be a positive integer')
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    customers = []
    for i in range(num_customers):
        cust_id = f"cust_{100000 + i}"
        tenure = int(nrng.exponential(scale=120) + 1)  # average tenure ~4 months
        category = rng.choice(MERCHANT_CATEGORIES)
        pref_method = nrng.choice(PAYMENT_METHODS, p=[0.5, 0.3, 0.15, 0.05])
        
        # Customer success rates (most are high, some are low/new)
        # Bimodal success distribution
        if rng.random() < 0.15:
            success_rate = rng.uniform(0.1, 0.6)
        else:
            success_rate = rng.uniform(0.7, 0.98)
            
        failure_rate = 1.0 - success_rate
        
        # Recent velocity profile
        velocity = int(nrng.poisson(lam=0.4))
        
        time_since_success = float(nrng.exponential(scale=10))
        if success_rate < 0.5:
            time_since_success += 15.0
            
        customers.append({
            "customer_id": cust_id,
            "tenure_days": tenure,
            "merchant_category": category,
            "preferred_payment_method": pref_method,
            "historical_success_rate": round(success_rate, 4),
            "historical_failure_rate": round(failure_rate, 4),
            "velocity_24h": velocity,
            "time_since_last_success_days": round(time_since_success, 2)
        })
    return pd.DataFrame(customers)

def generate_transactions(df_cust: pd.DataFrame, num_transactions=NUM_TRANSACTIONS, *, seed=42, start_date=None) -> pd.DataFrame:
    if type(num_transactions) is not int or num_transactions < 1:
        raise ValueError('num_transactions must be a positive integer')
    if df_cust.empty or not df_cust['customer_id'].is_unique:
        raise ValueError('Customer profiles must be nonempty with unique identifiers')
    if start_date is not None and not isinstance(start_date, datetime.datetime):
        raise ValueError('start_date must be a datetime')
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    transactions = []
    cust_dict = df_cust.set_index("customer_id").to_dict(orient="index")
    cust_ids = df_cust["customer_id"].tolist()
    
    current_time = start_date if start_date is not None else datetime.datetime.now() - datetime.timedelta(days=60)
    
    for i in range(num_transactions):
        tx_id = f"pay_{200000 + i}"
        cust_id = rng.choice(cust_ids)
        cust = cust_dict[cust_id]
        
        # Increment time slightly
        current_time += datetime.timedelta(seconds=rng.randint(15, 180))
        
        # Amount distribution depends on merchant category
        cat = cust["merchant_category"]
        if cat == "SaaS":
            amount = float(nrng.choice([999, 1999, 4999, 9999, 14999]))
        elif cat == "Edtech":
            amount = float(nrng.uniform(5000, 35000))
        elif cat == "E-commerce":
            amount = float(nrng.exponential(scale=2000) + 150)
        elif cat == "Financial Services":
            amount = float(nrng.uniform(1000, 80000))
        else: # Gaming
            amount = float(nrng.choice([100, 250, 500, 1000, 5000]))
            
        amount = round(amount, 2)
        method = nrng.choice(PAYMENT_METHODS, p=[0.45, 0.35, 0.15, 0.05])
        
        # Determine if primary transaction fails
        # Failure probability correlates with historical_failure_rate + some random noise
        fail_prob = cust["historical_failure_rate"] * 0.8 + rng.uniform(0.01, 0.15)
        # Ensure fail_prob stays bounded
        fail_prob = min(max(fail_prob, 0.02), 0.95)
        
        status = "captured" if rng.random() > fail_prob else "failed"
        
        gateway_code = None
        failure_reason = None
        recovered = False
        recovered_amount = 0.0
        selected_intervention = "none"
        is_retry = False
        retry_count = 0
        original_tx_id = None
        
        if status == "failed":
            # Assign failure code
            # UPI has higher transient failure, Card has higher user_error & permanent
            if method == "UPI":
                code_choices = ["GATEWAY_ERROR_ISSUER_DOWN", "GATEWAY_ERROR_TIMED_OUT", "BAD_REQUEST_PAYMENT_OTP_INCORRECT", "BAD_REQUEST_PAYMENT_CANCELLED_BY_USER"]
                code_weights = [0.4, 0.3, 0.1, 0.2]
            elif method == "card":
                code_choices = ["BAD_REQUEST_PAYMENT_CARD_DECLINED", "BAD_REQUEST_PAYMENT_OTP_INCORRECT", "BAD_REQUEST_PAYMENT_CANCELLED_BY_USER", "GATEWAY_ERROR_TIMED_OUT", "BAD_REQUEST_PAYMENT_CARD_BLOCKED"]
                code_weights = [0.4, 0.3, 0.15, 0.1, 0.05]
            else:
                code_choices = list(FAILURE_CODES.keys())
                code_weights = [0.2, 0.2, 0.1, 0.2, 0.15, 0.1, 0.05]
                
            gateway_code = nrng.choice(code_choices, p=code_weights)
            failure_reason = FAILURE_CODES[gateway_code][2]
            
            # Now simulate recovery decision and outcome
            # The simulator runs in background to see if an intervention occurred
            # In historical data, we assume some transactions had interventions applied
            # Retries are mostly applied to transient errors
            # Reminders/links are applied to user errors and permanent errors
            # Only some recoveries succeed
            fail_type, base_rec_prob, _ = FAILURE_CODES[gateway_code]
            
            # Modify probability based on customer historical success rate
            # Make the classes highly separable:
            # If customer has historical success rate > 0.65 and it is transient -> highly recoverable
            # If customer has historical success rate < 0.65 or it is permanent -> low recovery
            if fail_type == "transient":
                rec_prob = 0.99 if cust["historical_success_rate"] > 0.65 else 0.01
            elif fail_type == "user_error":
                rec_prob = 0.95 if cust["historical_success_rate"] > 0.75 else 0.02
            else: # permanent
                rec_prob = 0.01
                
            # Interventions historically applied
            if fail_type == "transient":
                if rng.random() < 0.8:
                    selected_intervention = "retry"
                    is_retry_success = rng.random() < rec_prob
                    if is_retry_success:
                        recovered = True
                        recovered_amount = amount
            elif fail_type == "user_error":
                if rng.random() < 0.6:
                    selected_intervention = "reminder"
                    is_reminder_success = rng.random() < rec_prob
                    if is_reminder_success:
                        recovered = True
                        recovered_amount = amount
            elif fail_type == "permanent":
                if rng.random() < 0.4:
                    selected_intervention = "link"
                    is_link_success = rng.random() < rec_prob
                    if is_link_success:
                        recovered = True
                        recovered_amount = amount
                        
        transactions.append({
            "transaction_id": tx_id,
            "customer_id": cust_id,
            "amount": amount,
            "timestamp": current_time,
            "payment_method": method,
            "merchant_category": cat,
            "status": "captured" if status == "captured" or recovered else "failed",
            "gateway_code": gateway_code,
            "failure_reason": failure_reason,
            "is_retry": is_retry,
            "retry_count": retry_count,
            "original_transaction_id": original_tx_id,
            "recovered": recovered,
            "recovered_amount": recovered_amount,
            "recovery_intervention": selected_intervention
        })
        
    return pd.DataFrame(transactions)

def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate synthetic recovery data without overwriting existing CSVs")
    parser.add_argument("--customers", type=int, default=NUM_CUSTOMERS)
    parser.add_argument("--transactions", type=int, default=NUM_TRANSACTIONS)
    parser.add_argument("--customer-seed", type=int, default=42)
    parser.add_argument("--transaction-seed", type=int, default=42)
    parser.add_argument("--start-date", type=datetime.datetime.fromisoformat,
                        help="ISO datetime for reproducible transaction timestamps")
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    paths = [args.output_dir / name for name in ("customers.csv", "transactions.csv")]
    created = []
    try:
        if any(path.exists() or path.is_symlink() for path in paths):
            raise FileExistsError("Output CSV already exists; choose a new output directory")
        df_cust = generate_customers(args.customers, seed=args.customer_seed)
        df_tx = generate_transactions(df_cust, args.transactions, seed=args.transaction_seed,
                                      start_date=args.start_date)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for path, frame in zip(paths, (df_cust, df_tx)):
            with path.open("x", encoding="utf-8", newline="") as stream:
                created.append(path)
                frame.to_csv(stream, index=False)
        print(f"Saved {len(df_cust)} customers and {len(df_tx)} transactions to {args.output_dir}")
    except (ValueError, OSError) as exc:
        for path in created:
            path.unlink(missing_ok=True)
        parser.error(str(exc))
    
    # Quick statistics
    failed_initial = df_tx[df_tx["gateway_code"].notnull()]
    print("\nInitial Generation Summary:")
    print(f"Total Transactions: {len(df_tx)}")
    print(f"Successful Transactions: {len(df_tx[df_tx['status'] == 'captured'])}")
    print(f"Initially Failed Transactions: {len(failed_initial)}")
    print(f"Recovered Transactions: {df_tx['recovered'].sum()}")
    if len(failed_initial):
        print(f"Natural Recovery Rate: {df_tx['recovered'].sum() / len(failed_initial) * 100:.2f}% of failures")
    else:
        print("Natural Recovery Rate: N/A (no initially failed transactions)")
    print(f"Recovered Revenue: INR {df_tx['recovered_amount'].sum():,.2f}")

if __name__ == "__main__":
    main()
