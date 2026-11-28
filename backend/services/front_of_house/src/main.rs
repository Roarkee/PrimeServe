// use axum::{Router, routing::get};
// use tokio::net::TcpListener;

// async fn health() -> &'static str {"ok"}
 
// #[tokio::main]
// async fn main() -> Result<(), Box<dyn std::error::Error>> {

//     let app = Router::new().route("/health", get(health));

//     let listener = TcpListener::bind("0.0.0.0:8000").await?;

//     axum::serve(listener, app).await?;

//     Ok(())

// }

use std::thread;
use std::sync::{Mutex, Arc};

fn main(){
    // we're going to make this collection sharable. ie it's going to have more than 
    // one owner

    let orders = Arc::new(Mutex::new(Vec::<String>::new()));
    // i have to understand this syntax here after the vec

    let waiters = ["Ama", "Kofi", "Kojo"];

    let mut handles = Vec::new();

    for waiter in waiters{
        let data = Arc::clone(&orders);


        let handle = thread::spawn(move || {
           let order = format!("{waiter} submitted an order");

        //    acquire the mutex lock
        let mut boss = data.lock().unwrap();

        boss.push(order);
        });

        handles.push(handle);
    }

    for handle in handles{
        handle.join().unwrap();
    }

    let final_orders = orders.lock().unwrap();
    println!("total order {}", final_orders.len());
    for x in final_orders.iter(){
        println!("{x}")
    }
}